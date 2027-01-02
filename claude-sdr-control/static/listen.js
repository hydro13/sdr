// Shared by the pages that let you listen to one channel (airband and FM radio): sound
// from the server, tuning and state. The page defines PAGE and the variable `channel`.
// Without PAGE.volumeKey there is no sound (weather station, SubGHz and APRS).
'use strict';

const AUDIO_RATE = 48000;
const SILENCE_LIMIT = 8000;  // ms without samples before the HackRF counts as gone
const PLAY_ICON = 'M7 4v16l13-8z', STOP_ICON = 'M6 6h12v12H6z';

const $ = id => document.getElementById(id);
let listening = false;
let attempt = 0;            // a newer tune or stop makes an older one give up
let audio = null, gain = null, playAt = 0;
let silence = null;         // timer that runs out when no samples arrive

/** h('button', { className: 'row', onclick }, 'text', child) */
function h(tag, properties = {}, ...children) {
    const element = Object.assign(document.createElement(tag), properties);
    element.append(...children.filter(child => child !== null));
    return element;
}

function showState(text, kind = '') {
    $('status-text').textContent = text;
    $('status-dot').className = kind;
}

const showIdle = () => showState('Not listening');

/** Tells that the gateway lowered the gain because of strong signals; see gain_guard.py. */
function showGain({ lowered_db = 0, overloaded = false } = {}) {
    let note = $('gain-note');
    if (!note) {
        note = h('p', { id: 'gain-note' });
        note.setAttribute('role', 'status');
        $('receiver').after(note);
    }
    note.hidden = !lowered_db;
    note.classList.toggle('bad', overloaded);
    const text = overloaded
        ? 'Much too strong, even with the lowest gain. Disconnect the antenna or move away from the transmitter to protect the HackRF.'
        : `Very strong signal: gain lowered by ${lowered_db} dB. It comes back by itself.`;
    if (note.textContent !== text) note.textContent = text;
}

async function getJson(path) {
    const reply = await fetch(path);
    const data = await reply.json().catch(() => ({}));
    if (!reply.ok) throw new Error(data.detail || data.message || `Error ${reply.status}`);
    return data;
}

const post = path => fetch(path, { method: 'POST' });
const pause = ms => new Promise(done => setTimeout(done, ms));

async function tune() {
    const mine = ++attempt;
    showState('Tuning…');
    try {
        for (let tries = 0; mine === attempt; tries++) {
            const reply = await post(`${PAGE.api}/tune/${channel}`);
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
    if (PAGE.volumeKey) {
        audio = new AudioContext({ sampleRate: AUDIO_RATE });
        gain = audio.createGain();
        gain.connect(audio.destination);
        playAt = 0;
        setVolume();
    }
    showListening();
    tune();
}

function stop(problem = '') {
    attempt++;
    clearTimeout(silence);
    listening = false;
    showGain();
    audio?.close();
    audio = null;
    showListening();
    PAGE.stopped();
    if (problem) showState(problem, 'bad');
    else showIdle();
    post(`${PAGE.api}/stop`).catch(() => {});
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

function connect() {
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${PAGE.ws}`);
    ws.binaryType = 'arraybuffer';
    ws.onopen = () => { if (!listening) showIdle(); };
    ws.onmessage = ({ data }) => {
        if (data instanceof ArrayBuffer) return play(data);
        const status = JSON.parse(data);
        if (status.gain && listening) showGain(status.gain);
        PAGE.onStatus(status);
    };
    ws.onclose = () => {
        showState('Connection lost, trying again…', 'bad');
        setTimeout(connect, 2000);
    };
}

function setVolume() {
    const value = $('volume').value;
    localStorage.setItem(PAGE.volumeKey, value);
    $('volume-value').textContent = `${value}%`;
    if (gain) gain.gain.value = value / 100;
}

/** Tabs of the side panel. */
for (const tab of document.querySelectorAll('#tabs button')) {
    tab.onclick = () => {
        for (const each of document.querySelectorAll('#tabs button')) {
            each.setAttribute('aria-selected', each === tab);
            $(`view-${each.dataset.view}`).hidden = each !== tab;
        }
    };
}

/** Buttons to choose a band, for the pages that receive a whole band; chosen() follows a choice. */
function buildBands(bands, chosen) {
    $('bands').append(...bands.map(band => h('button', { value: band, onclick: () => {
        channel = band;
        localStorage.setItem(PAGE.bandKey, band);
        rows = [];
        paint();
        showBand();
        chosen();
        if (listening) tune();
    } }, band, h('span', {}, ' MHz'))));
    showBand();
}

function showBand() {
    for (const button of $('bands').children) button.setAttribute('aria-pressed', button.value === channel);
}

/** The server may still be receiving from before this page was opened. */
function joinReception(status, bands) {
    if (!status.playing || listening || attempt) return;
    listening = true;
    channel = bands.find(band => Number(band) === status.band_mhz);
    showListening();
    showBand();
}

/** Called by the page once it is ready. */
function startPage() {
    $('listen').onclick = () => listening ? stop() : start();
    if (PAGE.volumeKey) {
        $('volume').oninput = setVolume;
        $('volume').value = localStorage.getItem(PAGE.volumeKey) || 80;
        setVolume();
    }
    showListening();
    connect();
}
