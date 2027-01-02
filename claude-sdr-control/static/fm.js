// FM radio page: stations, RDS and scanning. Sound and tuning are in listen.js.
'use strict';

const MAX_METER_DB = 40;
const LOG_LENGTH = 200;
const PAGE = {
    api: '/api/fm', ws: '/ws/fm', volumeKey: 'fm-volume',
    onStatus, channelHz, channelUnder,
    nearHz: 400e3, nearTick: 100e3, tuneText: ch => `${ch} ${nameOf(ch)}`,
    known: () => stations().map(({ ch }) => ch),
    stopped() {
        showSignal(null);
        showScan(null);
        showRds(null);
    },
};

const load = (key, otherwise) => JSON.parse(localStorage.getItem(key)) ?? otherwise;
let found = load('fm-stations', {});        // '95.8' -> { name, program_type, snr_db }
let own = load('fm-saved', {});             // '95.8' -> name
let channel = localStorage.getItem('fm-station') || '100.0';
let rds = null;
let scanning = false;

/** '95.8', or '95.85' for the few stations on the finer raster */
const format = mhz => (Math.round(mhz * 20) / 20).toFixed(Math.round(mhz * 20) % 2 ? 2 : 1);
const isStation = mhz => mhz >= 87.5 && mhz <= 108;
const nameOf = ch => own[ch] || found[ch]?.name || '';

function channelHz(ch) {
    return Number(ch) * 1e6;
}

function stations() {
    return [...new Set([...Object.keys(own), ...Object.keys(found)])]
        .map(ch => ({ ch, ...found[ch] })).sort((a, b) => a.ch - b.ch);
}

/** Station under the mouse: one from the list close by, else the nearest 0.1 MHz. */
function channelUnder(hz) {
    const near = stations().map(({ ch }) => ch).filter(ch => Math.abs(channelHz(ch) - hz) < 100e3)
        .sort((a, b) => Math.abs(channelHz(a) - hz) - Math.abs(channelHz(b) - hz))[0];
    const mhz = Math.round(hz / 1e5) / 10;
    return near || (isStation(mhz) ? format(mhz) : null);
}

function showChannel() {
    $('channel').value = channel;
    $('name').textContent = nameOf(channel) || rds?.name || 'Unnamed station';
    $('tuned-note').textContent = rds?.program_type || found[channel]?.program_type || '';
    $('star').setAttribute('aria-pressed', channel in own);
    for (const row of document.querySelectorAll('#channels .row')) {
        row.classList.toggle('selected', row.dataset.channel === channel);
    }
    window.paintScale?.();
}

function stationRow({ ch, program_type, snr_db }) {
    const row = h('button', { className: 'row', onclick: () => select(ch) },
        h('span', { className: 'name' }, nameOf(ch) || 'Unnamed station'), h('span', { className: 'right' }, ch),
        h('span', { className: 'line2' }, program_type || ''),
        h('span', { className: 'right line2' }, snr_db === undefined ? '' : `${snr_db} dB`));
    row.dataset.channel = ch;
    return row;
}

function buildStations() {
    const all = stations();
    const saved = all.filter(({ ch }) => ch in own), others = all.filter(({ ch }) => !(ch in own));
    const items = [];
    if (saved.length) items.push(h('div', { className: 'day' }, 'Saved'), ...saved.map(stationRow));
    if (others.length) items.push(h('div', { className: 'day' }, 'Found'), ...others.map(stationRow));
    if (!all.length) items.push(h('p', { className: 'empty' }, 'Scan to find the stations you can receive, or enter a frequency.'));
    $('channels').replaceChildren(...items);
    showChannel();
}

function saveOwn() {
    localStorage.setItem('fm-saved', JSON.stringify(own));
    buildStations();
}

function addStations(list) {
    let changed = false;
    for (const { mhz, name, program_type, snr_db } of list) {
        const ch = format(mhz), old = found[ch];
        if (old && old.name === name && old.program_type === program_type && Math.abs(old.snr_db - snr_db) < 3) continue;
        found[ch] = { name: name || old?.name || '', program_type: program_type || old?.program_type || '', snr_db };
        changed = true;
    }
    if (!changed) return;
    localStorage.setItem('fm-stations', JSON.stringify(found));
    buildStations();
}

function select(ch) {
    channel = ch;
    localStorage.setItem('fm-station', ch);
    showRds(null);
    if (listening) tune();
    else start();
}

function step(direction) {
    const mhz = Math.round(channel * 10 + direction) / 10;
    if (!isStation(mhz)) return;
    if (listening) return select(format(mhz));
    channel = format(mhz);
    localStorage.setItem('fm-station', channel);
    showChannel();
}

function showSignal(snr) {
    $('bar').style.width = `${Math.max(0, Math.min(1, (snr ?? 0) / MAX_METER_DB)) * 100}%`;
    $('bar').classList.toggle('live', snr >= 15);
    $('snr').textContent = snr === null ? '–' : `${Math.round(snr)} dB`;
}

let shownRds = '';
function showRds(news) {
    const key = JSON.stringify([channel, news]);
    if (key === shownRds) return;
    shownRds = key;
    if (news?.text && news.text !== rds?.text) logText(news);
    rds = news;
    $('radio-text').textContent = news?.text || '';
    const facts = [
        ['Station', news?.name],
        ['Type', news?.program_type],
        ['Identification', news?.pi],
        ['Traffic', news?.traffic_announcement ? 'Traffic news now' : news?.traffic_programme ? 'Sends traffic news' : ''],
    ].filter(([, value]) => value).flatMap(([label, value]) => [h('dt', {}, label), h('dd', {}, value)]);
    const others = (news?.alternatives || []).map(format).filter(ch => ch !== channel);
    if (others.length) {
        facts.push(h('dt', {}, 'Also on'), h('dd', {}, ...others.map(ch => h('button', { onclick: () => select(ch) }, ch))));
    }
    $('facts').replaceChildren(...(facts.length ? facts : [h('dd', { className: 'empty', style: 'grid-column:1/-1' },
        'Details appear when the station sends RDS and is received well enough.')]));
    showChannel();
}

function logText({ text, name }) {
    const first = $('log').firstChild;
    if (first?.dataset.text === text && first.dataset.channel === channel) return;
    const ch = channel;
    const row = h('button', { className: 'row', title: text, onclick: () => select(ch) },
        h('span', { className: 'name' }, text), h('span', { className: 'right' }, new Date().toLocaleTimeString()),
        h('span', { className: 'line2' }, nameOf(ch) || name || ch));
    row.dataset.text = text;
    row.dataset.channel = ch;
    $('log').prepend(row);
    if ($('log').children.length > LOG_LENGTH) $('log').lastChild.remove();
    $('log-empty').hidden = true;
}

function showScan(progress) {
    scanning = progress !== null;
    $('scan').textContent = scanning ? 'Stop scanning' : 'Scan for stations';
    $('scan-progress').firstElementChild.style.width = `${(progress ?? 0) * 100}%`;
}

async function toggleScan() {
    if (scanning) return tune();                    // tuning ends the scan
    if (!listening) {
        start();
        const mine = attempt;
        while (mine === attempt && listening && $('snr').textContent === '–') await pause(200);
        if (mine !== attempt || !listening) return;
    }
    const reply = await post('/api/fm/scan');
    if (!reply.ok) return showState((await reply.json().catch(() => ({}))).message || 'The scan did not start', 'bad');
    found = {};                                     // saved stations stay
    buildStations();
}

function onStatus(status) {
    addStations(status.stations);
    if (!listening) return;
    if (!status.playing) {
        if (status.error) stop(status.error);
        return;
    }
    if (status.spectrum) {
        expectSamples();
        addSpectrum(status.spectrum);
    }
    showScan(status.scan);
    if (status.scan !== null) return showState('Scanning…');
    if (format(status.station_mhz) !== channel) return;
    if (!status.spectrum) return;
    showSignal(status.snr_db);
    showRds(status.rds);
    showState('Playing', 'good');
}

function toggleStar() {
    if (channel in own) {
        delete own[channel];
        return saveOwn();
    }
    $('save-title').textContent = `Save ${channel}`;
    $('save-name').value = nameOf(channel) || rds?.name || '';
    $('place').dataset.channel = channel;
    $('place').hidden = false;
    $('save-name').select();
}

$('down').onclick = () => step(-1);
$('up').onclick = () => step(1);
$('channel').onfocus = () => $('channel').select();
$('channel').onkeydown = event => { if (event.key === 'Enter') $('channel').blur(); };
$('channel').onchange = () => {
    const mhz = parseFloat($('channel').value.replace(',', '.'));
    if (isStation(mhz)) return select(format(mhz));
    showChannel();
    if (!listening) showState('Use a frequency from 87.5 to 108', 'bad');
};
$('scan').onclick = toggleScan;
$('star').onclick = toggleStar;
$('save-cancel').onclick = () => { $('place').hidden = true; };
$('place').onkeydown = event => { if (event.key === 'Escape') $('place').hidden = true; };
$('place').onsubmit = event => {
    event.preventDefault();
    own[$('place').dataset.channel] = $('save-name').value.trim() || $('place').dataset.channel;
    $('place').hidden = true;
    saveOwn();
};

buildStations();
showRds(null);
startPage();
