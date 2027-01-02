// Airband page: tune, play the PCM sound from the server and show the signal.
'use strict';

const AUDIO_RATE = 48000;
const MAX_METER_DB = 40;
const LOG_LENGTH = 100;
const SILENCE_LIMIT = 8000;  // ms without samples before the HackRF counts as gone
const PLAY_ICON = 'M7 4v16l13-8z', STOP_ICON = 'M6 6h12v12H6z';

const $ = id => document.getElementById(id);
let own = JSON.parse(localStorage.getItem('airband-channels') || '[]');     // [channel, name]
let airport = [];           // [channel, name, note] of the chosen airport
let airportInfo = null;
let channel = localStorage.getItem('airband-channel') || '118.000';
let listening = false;
let attempt = 0;            // a newer tune or stop makes an older one give up
let audio = null, gain = null, playAt = 0;
let heardSince = null;
let silence = null;         // timer that runs out when no samples arrive

/** h('button', { className: 'row', onclick }, 'text', child) */
function h(tag, properties = {}, ...children) {
    const element = Object.assign(document.createElement(tag), properties);
    element.append(...children.filter(child => child !== null));
    return element;
}

// Channel names end in 00 05 10 15 25 30 35 40 50 55 60 65 75 80 85 90
const isChannel = khz => khz >= 118000 && khz < 137000 && khz % 5 === 0 && khz % 25 !== 20;
const format = khz => (khz / 1000).toFixed(3);
const toKhz = text => Math.round(parseFloat(text.replace(',', '.')) * 1000);
const find = ch => [...own, ...airport].find(([each]) => each === ch);
const nameOf = ch => find(ch)?.[1] || '';

function showState(text, kind = '') {
    $('status-text').textContent = text;
    $('status-dot').className = kind;
}

const showIdle = () => showState('Not listening');

function showChannel() {
    const [, name, note] = find(channel) || [];
    $('channel').value = channel;
    $('name').textContent = name || 'Unnamed channel';
    $('tuned-note').textContent = [airport.some(([ch]) => ch === channel) && airportInfo.name, note].filter(Boolean).join(', ');
    $('star').setAttribute('aria-pressed', own.some(([ch]) => ch === channel));
    for (const row of document.querySelectorAll('#channels .row')) {
        row.classList.toggle('selected', row.dataset.channel === channel);
    }
    window.paintScale?.();
}

function channelRow([ch, name, note]) {
    const row = h('button', { className: 'row', onclick: () => select(ch) },
        h('span', { className: 'name' }, name || ch), h('span', { className: 'right' }, ch),
        note ? h('span', { className: 'line2', title: note }, note) : null);
    row.dataset.channel = ch;
    return row;
}

function buildChannels() {
    const items = [];
    if (own.length) {
        items.push(h('div', { className: 'day' }, 'Saved'), ...own.map(each => h('div', { className: 'own' },
            channelRow(each),
            h('button', {
                className: 'remove', title: 'Remove', ariaLabel: `Remove ${each[1]}`,
                onclick: () => saveOwn(own.filter(other => other !== each)),
            }, '✕'))));
    }
    if (airportInfo) {
        items.push(h('div', { className: 'day' }, airportInfo.name), ...airport.map(channelRow),
            h('p', { className: 'fine' }, 'Channels from ',
                h('a', { href: 'https://ourairports.com/data/', target: '_blank', rel: 'noopener' }, 'OurAirports'),
                `, kept by volunteers; list of ${airportInfo.updated}. They can be out of date, and some countries do not allow listening.`));
    } else {
        items.push(h('p', { className: 'empty' }, 'Search an airport to see its channels.'));
    }
    $('channels').replaceChildren(...items);
    showChannel();
}

function saveOwn(channels) {
    own = channels;
    localStorage.setItem('airband-channels', JSON.stringify(own));
    buildChannels();
}

async function getJson(path) {
    const reply = await fetch(path);
    const data = await reply.json().catch(() => ({}));
    if (!reply.ok) throw new Error(data.detail || data.message || `Error ${reply.status}`);
    return data;
}

/** Results or a message in place of the channels; nothing shows the channels again. */
function showAirports(...items) {
    $('airports').replaceChildren(...items.map(item => typeof item === 'string'
        ? h('p', { className: 'empty' }, item) : item));
    $('airports').hidden = !items.length;
    $('channels').hidden = !!items.length;
}

async function loadAirport(code) {
    showAirports('Loading the channels…');
    try {
        airportInfo = await getJson(`/api/airband/airports/${encodeURIComponent(code)}`);
        airport = airportInfo.channels.map(({ channel, kinds, notes }) =>
            [channel, kinds.join(' / ') || notes[0] || '', notes.join(', ')]);
        localStorage.setItem('airband-airport', code);
        $('airport').value = '';
        showAirports();
        buildChannels();
    } catch (error) {
        showAirports(error.message);
    }
}

let searching = 0;
async function searchAirports() {
    const mine = ++searching;
    const text = $('airport').value.trim();
    if (text.length < 2) return showAirports();
    await pause(250);                               // until the typing stops
    if (mine !== searching) return;
    if ($('airports').hidden) showAirports('Searching…');
    try {
        const found = await getJson(`/api/airband/airports?${new URLSearchParams({ search: text })}`);
        if (mine !== searching) return;
        if (!found.length) return showAirports('No airport with known channels found.');
        showAirports(...found.map(each => h('button', { className: 'row', onclick: () => loadAirport(each.code) },
            h('span', { className: 'name' }, each.name),
            h('span', { className: 'right' }, each.iata || each.code),
            h('span', { className: 'line2' }, [each.city, each.country].filter(Boolean).join(', ')))));
    } catch (error) {
        if (mine === searching) showAirports(error.message);
    }
}

function select(ch) {
    endTransmission();
    channel = ch;
    localStorage.setItem('airband-channel', ch);
    showChannel();
    if (listening) tune();
}

function step(direction) {
    let khz = toKhz(channel);
    do khz += 5 * direction; while (khz % 25 === 20);
    if (isChannel(khz)) select(format(khz));
}

const post = path => fetch(path, { method: 'POST' });
const pause = ms => new Promise(done => setTimeout(done, ms));

async function tune() {
    const mine = ++attempt;
    showState('Tuning…');
    try {
        for (let tries = 0; mine === attempt; tries++) {
            const reply = await post(`/api/airband/tune/${channel}`);
            if (mine !== attempt) return;
            if (reply.ok) return expectSamples();
            const { message } = await reply.json().catch(() => ({}));
            if (reply.status !== 503 || tries === 12) throw new Error(message || `Error ${reply.status}`);
            showState('Starting the receiver…');
            if (tries === 0) await post('/api/v1/gateway/start');
            await pause(1500);
        }
    } catch (error) {
        if (mine === attempt) stop(error.message);
    }
}

function expectSamples() {
    clearTimeout(silence);
    silence = setTimeout(() => {
        stop('No signal from the HackRF');
        $('waterfall-empty').textContent = 'The HackRF sends nothing. Check the cable, and put a PortaPack in HackRF mode. Then press Listen again.';
        $('waterfall-empty').hidden = false;
        post('/api/v1/gateway/stop');               // it still holds on to the old connection
    }, SILENCE_LIMIT);
}

function start() {
    listening = true;
    audio = new AudioContext({ sampleRate: AUDIO_RATE });
    gain = audio.createGain();
    gain.connect(audio.destination);
    playAt = 0;
    setVolume();
    showListening();
    tune();
}

function stop(problem = '') {
    attempt++;
    clearTimeout(silence);
    listening = false;
    endTransmission();
    audio?.close();
    audio = null;
    showListening();
    showSignal(null, false);
    if (problem) showState(problem, 'bad');
    else showIdle();
    post('/api/airband/stop').catch(() => {});
}

function showListening() {
    $('listen-text').textContent = listening ? 'Stop' : 'Listen';
    $('listen-icon').setAttribute('d', listening ? STOP_ICON : PLAY_ICON);
    $('listen').setAttribute('aria-pressed', listening);
}

function play(data) {
    if (!audio) return;
    const pcm = new Int16Array(data);
    const buffer = audio.createBuffer(1, pcm.length, AUDIO_RATE);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) samples[i] = pcm[i] / 32768;
    const now = audio.currentTime;
    if (playAt > now + 1) return;                   // too far behind: skip
    if (playAt < now) playAt = now + 0.15;
    const source = audio.createBufferSource();
    source.buffer = buffer;
    source.connect(gain);
    source.start(playAt);
    playAt += buffer.duration;
}

function showSignal(snr, open) {
    $('bar').style.width = `${Math.max(0, Math.min(1, (snr ?? 0) / MAX_METER_DB)) * 100}%`;
    $('bar').classList.toggle('live', open);
    $('snr').textContent = snr === null ? '–' : `${Math.max(0, Math.round(snr))} dB`;
}

function endTransmission() {
    if (!heardSince) return;
    const ch = channel, name = nameOf(ch);
    const seconds = (Date.now() - heardSince) / 1000;
    $('log').prepend(h('button', { className: 'row', onclick: () => select(ch) },
        h('span', { className: 'name' }, name || ch),
        h('span', { className: 'right' }, new Date(heardSince).toLocaleTimeString()),
        h('span', { className: 'line2' }, name ? ch : ''),
        h('span', { className: 'right line2' }, `${seconds.toFixed(1)} s`)));
    if ($('log').children.length > LOG_LENGTH) $('log').lastChild.remove();
    $('log-empty').hidden = true;
    heardSince = null;
}

function onStatus(status) {
    showSquelch(status.squelch_db);
    if (!listening) return;
    if (!status.playing) {
        if (status.error) stop(status.error);
        return;
    }
    if (status.spectrum) {
        expectSamples();
        addSpectrum(status.spectrum);
    }
    if (Math.abs(status.channel_mhz - parseFloat(channel)) > 0.0001) return;
    showSignal(status.snr_db, status.squelch_open);
    if (status.snr_db === 0) return;                // nothing received yet
    if (status.squelch_open) heardSince ??= Date.now();
    else endTransmission();
    if (status.squelch_open) showState('Receiving', 'good');
    else showState('Waiting for a transmission');
}

function connect() {
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/airband`);
    ws.binaryType = 'arraybuffer';
    ws.onopen = () => { if (!listening) showIdle(); };
    ws.onmessage = ({ data }) => data instanceof ArrayBuffer ? play(data) : onStatus(JSON.parse(data));
    ws.onclose = () => {
        showState('Connection lost, trying again…', 'bad');
        setTimeout(connect, 2000);
    };
}

function showSquelch(db) {
    if (document.activeElement !== $('squelch')) $('squelch').value = db;
    const value = Number($('squelch').value);
    $('squelch-value').textContent = value ? `${value} dB` : 'Off';
}

function setVolume() {
    const value = $('volume').value;
    localStorage.setItem('airband-volume', value);
    $('volume-value').textContent = `${value}%`;
    if (gain) gain.gain.value = value / 100;
}

function toggleStar() {
    if (own.some(([ch]) => ch === channel)) return saveOwn(own.filter(([ch]) => ch !== channel));
    $('save-title').textContent = `Save ${channel}`;
    $('save-name').value = nameOf(channel) && [airportInfo?.code, nameOf(channel)].filter(Boolean).join(' ');
    $('place').dataset.channel = channel;
    $('place').hidden = false;
    $('save-name').select();
}

$('listen').onclick = () => listening ? stop() : start();
$('down').onclick = () => step(-1);
$('up').onclick = () => step(1);
$('channel').onfocus = () => $('channel').select();
$('channel').onkeydown = event => { if (event.key === 'Enter') $('channel').blur(); };
$('channel').onchange = () => {
    const khz = toKhz($('channel').value);
    if (isChannel(khz)) return select(format(khz));
    showChannel();
    if (!listening) showState('Use a channel from 118.000 to 136.990', 'bad');
};
$('squelch').oninput = () => showSquelch($('squelch').value);
$('squelch').onchange = () => {
    post(`/api/airband/squelch/${$('squelch').value}`);
    $('squelch').blur();
};
$('volume').oninput = setVolume;
$('airport').oninput = searchAirports;
$('star').onclick = toggleStar;
$('save-cancel').onclick = () => { $('place').hidden = true; };
$('place').onkeydown = event => { if (event.key === 'Escape') $('place').hidden = true; };
$('place').onsubmit = event => {
    event.preventDefault();
    const ch = $('place').dataset.channel;
    $('place').hidden = true;
    saveOwn([...own.filter(([each]) => each !== ch), [ch, $('save-name').value.trim() || ch]]);
};
for (const tab of document.querySelectorAll('#tabs button')) {
    tab.onclick = () => {
        for (const each of document.querySelectorAll('#tabs button')) {
            each.setAttribute('aria-selected', each === tab);
            $(`view-${each.dataset.view}`).hidden = each !== tab;
        }
    };
}

$('volume').value = localStorage.getItem('airband-volume') || 80;
setVolume();
showSquelch(10);
showListening();
buildChannels();
if (localStorage.getItem('airband-airport')) loadAirport(localStorage.getItem('airband-airport'));
connect();
