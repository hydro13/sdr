// Airband page: channels, airports and the signal. Sound and tuning are in listen.js.
'use strict';

const CLICK_PIXELS = 7;
const PEAK_LEVEL = 65;                              // 8 dB above the noise, see airband_decoder.py
const PEAK_ROWS = 50;                               // 5 seconds
const STEP_HZ = 25000 / 3;

const PAGE = {
    api: '/api/airband', ws: '/ws/airband', volumeKey: 'airband-volume',
    onStatus, channelHz, channelUnder,
    nearHz: 200e3, nearTick: 25e3, tuneText: ch => `${ch} ${nameOf(ch)}`,
    known: () => [...own, ...airport].map(([ch]) => ch),
    stopped() {
        endTransmission();
        showSignal(null, false);
    },
};

const MAX_METER_DB = 40;
const LOG_LENGTH = 100;

let own = JSON.parse(localStorage.getItem('airband-channels') || '[]');     // [channel, name]
let airport = [];           // [channel, name, note] of the chosen airport
let airportInfo = null;
let channel = localStorage.getItem('airband-channel') || '118.000';
let heardSince = null;

// Channel names end in 00 05 10 15 25 30 35 40 50 55 60 65 75 80 85 90
const isChannel = khz => khz >= 118000 && khz < 137000 && khz % 5 === 0 && khz % 25 !== 20;
const format = khz => (khz / 1000).toFixed(3);
const toKhz = text => Math.round(parseFloat(text.replace(',', '.')) * 1000);
const find = ch => [...own, ...airport].find(([each]) => each === ch);
const nameOf = ch => find(ch)?.[1] || '';

// 118.000 and 118.005 are the same frequency, see channel_to_hz in airband_decoder.py
function channelHz(ch) {
    const khz = toKhz(ch);
    return (khz - khz % 25) * 1000 + { 0: 0, 5: 0, 10: STEP_HZ, 15: 2 * STEP_HZ }[khz % 25];
}

function channelAt(hz) {
    const step = Math.round(hz / STEP_HZ);
    const base = Math.floor(step / 3) * 25;
    const names = [[0, 5], [10], [15]][step % 3].map(extra => base + extra);
    const khz = names.find(name => nameOf(format(name))) ?? names[0];
    return isChannel(khz) ? format(khz) : null;
}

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

/** Channel under the mouse: of a transmission close by, else of the airport, else the nearest. */
function channelUnder(hz, perPixel) {
    const reach = Math.min(CLICK_PIXELS * perPixel, 1.5 * STEP_HZ);
    const peak = rows.slice(0, PEAK_ROWS).map(row => strongest(row, hz - reach, hz + reach))
        .reduce((best, each) => each.level > best.level ? each : best, { level: 0 });
    if (peak.level >= PEAK_LEVEL) return channelAt(peak.hz);
    const known = [...airport, ...own].map(([ch]) => ch)
        .filter(ch => Math.abs(channelHz(ch) - hz) <= reach)
        .sort((a, b) => Math.abs(channelHz(a) - hz) - Math.abs(channelHz(b) - hz))[0];
    return known || channelAt(hz);
}

function showSquelch(db) {
    if (document.activeElement !== $('squelch')) $('squelch').value = db;
    const value = Number($('squelch').value);
    $('squelch-value').textContent = value ? `${value} dB` : 'Off';
}

function toggleStar() {
    if (own.some(([ch]) => ch === channel)) return saveOwn(own.filter(([ch]) => ch !== channel));
    $('save-title').textContent = `Save ${channel}`;
    $('save-name').value = nameOf(channel) && [airportInfo?.code, nameOf(channel)].filter(Boolean).join(' ');
    $('place').dataset.channel = channel;
    $('place').hidden = false;
    $('save-name').select();
}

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

showSquelch(10);
buildChannels();
if (localStorage.getItem('airband-airport')) loadAirport(localStorage.getItem('airband-airport'));
startPage();
