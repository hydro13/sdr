// Weather station page: the sensors heard, their values and a day of history. Tuning is in
// listen.js; the server decodes with rtl_433.
'use strict';

const BANDS = ['433.92', '868.3'];
const PAGE = {
    api: '/api/weather', ws: '/ws/weather',
    onStatus, channelHz: band => band * 1e6, channelUnder: () => null,
    nearHz: 800e3, nearTick: 200e3, tuneText: band => `${band} MHz`,
    known: () => [],
    stopped() {},
};
const COMPASS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
const KINDS = {                                     // label, unit, decimals
    temperature: ['Temperature', '°C', 1], humidity: ['Humidity', '%', 0], pressure: ['Pressure', 'hPa', 0],
    wind: ['Wind', 'km/h', 0], gust: ['Gusts', 'km/h', 0], wind_direction: ['Wind from', '', 0],
    rain: ['Rain, total', 'mm', 1], rain_rate: ['Rain', 'mm/h', 1], uv: ['UV index', '', 0],
    light: ['Light', 'lux', 0], moisture: ['Soil moisture', '%', 0],
};
const SVG = 'http://www.w3.org/2000/svg';

let channel = BANDS.includes(localStorage.getItem('weather-band')) ? localStorage.getItem('weather-band') : BANDS[0];
let names = JSON.parse(localStorage.getItem('weather-names') || '{}');      // sensor key -> own name
let sensors = [];
let selected = localStorage.getItem('weather-sensor');
let kind = 'temperature';                           // what the graph shows
let history = [];
let historyOf = '';                                 // the sensor and message that `history` belongs to

const nameOf = band => `${band} MHz`;               // for the waterfall
const isSure = sensor => sensor.times_heard > 1;       // noise now and then looks like a sensor, but not twice
const titleOf = sensor => names[sensor.key] || sensor.model;
const write = (name, value) => name === 'wind_direction'
    ? COMPASS[Math.round(value / 22.5) % 16] : value.toFixed(KINDS[name][2]);
const withUnit = (name, value) => [write(name, value), KINDS[name][1]].filter(Boolean).join(' ');

function ago(time) {
    const seconds = Math.max(0, (Date.now() - new Date(time)) / 1000);
    if (seconds < 60) return 'just now';
    if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
    return `${Math.floor(seconds / 3600)} h ago`;
}

function select(key) {
    if (BANDS.includes(key)) return;                // the flag above the waterfall
    selected = key;
    localStorage.setItem('weather-sensor', key);
    showSensors();
}

function chooseBand(band) {
    channel = band;
    localStorage.setItem('weather-band', band);
    rows = [];
    paint();
    showBand();
    if (listening) tune();
}

function showBand() {
    for (const button of $('bands').children) button.setAttribute('aria-pressed', button.value === channel);
    const count = sensors.filter(isSure).length;
    $('name').textContent = count ? `${count} sensor${count === 1 ? '' : 's'} heard` : 'No sensors heard yet';
    $('tuned-note').textContent = listening ? 'Most sensors send about once a minute' : '';
}

/** The chosen sensor, or the first one that is certain. */
const shownSensor = () => sensors.find(({ key }) => key === selected) || sensors.find(isSure);

function sensorRow(sensor) {
    const main = Object.keys(KINDS).find(each => each in sensor.values);
    const rest = Object.keys(KINDS).filter(each => each !== main && each in sensor.values).slice(0, 2);
    const row = h('button', { className: 'row', onclick: () => select(sensor.key) },
        h('span', { className: 'name' }, titleOf(sensor)),
        h('span', { className: 'right' }, withUnit(main, sensor.values[main])),
        h('span', { className: 'line2' }, rest.map(each => withUnit(each, sensor.values[each])).join(', ')),
        h('span', { className: 'right line2' }, ago(sensor.last_heard)));
    row.classList.toggle('selected', sensor === shownSensor());
    return row;
}

/** Everything about the sensors; only touches the page when something changed. */
let shownSensors = '';
function showSensors() {
    const state = JSON.stringify([sensors, selected, names, kind, listening, sensors.map(each => ago(each.last_heard))]);
    if (state === shownSensors) return;
    shownSensors = state;
    showBand();
    const sure = sensors.filter(isSure), unsure = sensors.filter(each => !isSure(each));
    $('channels').replaceChildren(
        ...(sensors.length ? sure.map(sensorRow) : [h('p', { className: 'empty' }, 'Sensors appear here once they are heard.')]),
        ...(unsure.length ? [h('div', { className: 'day' }, 'Heard once, may be a misreading'), ...unsure.map(sensorRow)] : []));
    const sensor = shownSensor();
    $('sensor-empty').hidden = !!sensor;
    $('sensor-body').hidden = !sensor;
    $('sensor-empty').textContent = listening
        ? 'Waiting for a sensor. Most send about once a minute, so give it a few minutes. If nothing comes in, try the other band.'
        : 'Press Listen to receive wireless thermometers and weather stations nearby.';
    if (!sensor) return;
    $('sensor-name').textContent = titleOf(sensor);
    $('sensor-note').textContent = [
        names[sensor.key] && sensor.model,
        sensor.channel !== null && `channel ${sensor.channel}`, sensor.id !== null && `ID ${sensor.id}`,
        `${sensor.band_mhz} MHz`,
        isSure(sensor) ? `heard ${sensor.times_heard} times` : 'heard once, may be a misreading',
        sensor.battery_ok === false && 'battery low',
    ].filter(Boolean).join(', ');
    const kinds = Object.keys(KINDS).filter(each => each in sensor.values);
    if (!kinds.includes(kind)) kind = kinds[0];
    $('values').replaceChildren(...kinds.map(each => {
        const button = h('button', { onclick: () => { kind = each; showSensors(); } },
            h('span', {}, KINDS[each][0]),
            h('strong', {}, write(each, sensor.values[each]), h('small', {}, KINDS[each][1] && ` ${KINDS[each][1]}`)));
        button.setAttribute('aria-pressed', each === kind);
        return button;
    }));
    showHistory(sensor);
}

async function showHistory(sensor) {
    const wanted = `${sensor.key} ${sensor.last_heard}`;
    if (wanted !== historyOf) {
        historyOf = wanted;
        const reply = await getJson(`/api/weather/history?key=${encodeURIComponent(sensor.key)}`).catch(() => ({ history: [] }));
        if (wanted !== historyOf) return;           // a newer one is on its way
        history = reply.history;
    }
    drawGraph();
}

function svg(tag, attributes, text = '') {
    const element = document.createElementNS(SVG, tag);
    for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
    element.textContent = text;
    return element;
}

/** Round steps for about `count` lines between two values. */
function ticks(low, high, count) {
    const rough = (high - low) / count, power = 10 ** Math.floor(Math.log10(rough));
    const step = [1, 2, 5, 10].map(each => each * power).find(each => each >= rough);
    const list = [];
    for (let i = Math.ceil(low / step); i * step <= high; i++) list.push(i * step);
    return { list, decimals: Math.max(0, -Math.floor(Math.log10(step))) };
}

const clock = time => time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

function drawGraph() {
    const box = $('graph'), width = box.clientWidth, height = box.clientHeight;
    const points = history.filter(each => kind in each).map(each => ({ at: new Date(each.time), value: each[kind] }));
    if (points.length < 2) {
        box.replaceChildren(h('p', { className: 'empty' }, 'The graph starts when the sensor has been heard for a few minutes.'));
        return;
    }
    if (width < 100 || height < 60) return;
    const left = 44, right = width - 14, top = 12, bottom = height - 24;
    let low = Math.min(...points.map(p => p.value)), high = Math.max(...points.map(p => p.value));
    const room = Math.max((high - low) * 0.1, kind === 'wind_direction' ? 10 : 0.5);
    [low, high] = [low - room, high + room];
    const first = points[0].at, span = points.at(-1).at - first;
    const toX = at => left + (at - first) / span * (right - left);
    const toY = value => bottom - (value - low) / (high - low) * (bottom - top);
    const drawing = svg('svg', { width, height, role: 'img', 'aria-label': `${KINDS[kind][0]} over time` });
    const scale = ticks(low, high, Math.max(2, Math.floor((bottom - top) / 38)));
    for (const value of scale.list) {
        drawing.append(svg('line', { class: 'grid', x1: left, x2: right, y1: toY(value), y2: toY(value) }),
            svg('text', { x: left - 7, y: toY(value) + 4, 'text-anchor': 'end' }, value.toFixed(scale.decimals)));
    }
    const count = Math.max(1, Math.floor((right - left) / 130));
    for (let i = 0; i <= count; i++) {
        const at = new Date(+first + span * i / count);
        drawing.append(svg('text', { x: toX(at), y: height - 7, 'text-anchor': i === 0 ? 'start' : i === count ? 'end' : 'middle' }, clock(at)));
    }
    // A gap in the line where the sensor was not heard for a while
    let path = '';
    points.forEach((p, i) => {
        const gap = !i || p.at - points[i - 1].at > 15 * 60e3;
        path += `${gap ? 'M' : 'L'}${toX(p.at).toFixed(1)} ${toY(p.value).toFixed(1)}`;
    });
    drawing.append(svg('path', { class: 'line', d: path }));
    const dot = svg('circle', { class: 'dot', r: 4 }), tip = h('div', { className: 'tip' });
    const show = p => {
        dot.setAttribute('cx', toX(p.at));
        dot.setAttribute('cy', toY(p.value));
        tip.textContent = `${withUnit(kind, p.value)} at ${clock(p.at)}`;
        tip.style.left = `${Math.max(left, Math.min(right - tip.offsetWidth, toX(p.at) - tip.offsetWidth / 2))}px`;
        tip.style.top = `${toY(p.value) > top + 36 ? toY(p.value) - 34 : toY(p.value) + 12}px`;
    };
    drawing.append(dot);
    box.replaceChildren(drawing, tip);
    const leave = () => { show(points.at(-1)); tip.hidden = true; };
    box.onpointermove = event => {
        const x = event.clientX - box.getBoundingClientRect().left;
        tip.hidden = false;
        show(points.reduce((best, p) => Math.abs(toX(p.at) - x) < Math.abs(toX(best.at) - x) ? p : best));
    };
    box.onpointerleave = leave;
    leave();
}

function onStatus(status) {
    sensors = status.sensors;
    $('others').hidden = !status.others;
    $('others').textContent = `Also heard ${status.others} message${status.others === 1 ? '' : 's'} of other devices, such as remotes.`;
    if (status.playing && !listening && !attempt) {     // still receiving from before this page was opened
        listening = true;
        channel = BANDS.find(band => Number(band) === status.band_mhz);
        showListening();
    }
    showSensors();
    if (!listening) return;
    if (!status.playing) {
        if (status.error) stop(status.error);
        return;
    }
    if (!status.spectrum || status.band_mhz !== Number(channel)) return;
    expectSamples();
    addSpectrum(status.spectrum);
    showState('Receiving', 'good');
}

$('bands').append(...BANDS.map(band => h('button', { value: band, onclick: () => chooseBand(band) }, `${band} MHz`)));
$('rename').onclick = () => {
    const { key } = shownSensor();
    $('place').dataset.key = key;
    $('save-name').value = names[key] || '';
    $('place').hidden = false;
    $('save-name').focus();
};
$('save-cancel').onclick = () => { $('place').hidden = true; };
$('place').onkeydown = event => { if (event.key === 'Escape') $('place').hidden = true; };
$('place').onsubmit = event => {
    event.preventDefault();
    const key = $('place').dataset.key, name = $('save-name').value.trim();
    if (name) names[key] = name;
    else delete names[key];
    localStorage.setItem('weather-names', JSON.stringify(names));
    $('place').hidden = true;
    showSensors();
};
new ResizeObserver(() => { if (!$('sensor-body').hidden) drawGraph(); }).observe($('graph'));
setInterval(showSensors, 10000);                    // "2 min ago" moves on

showBand();
showSensors();
startPage();
