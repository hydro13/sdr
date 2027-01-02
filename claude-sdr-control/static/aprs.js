// APRS page: stations of radio amateurs on a map, with what they tell about themselves.
// Tuning is in listen.js; the server reads the packets.
'use strict';

const REGIONS = {
    '144.8': 'Europe', '144.39': 'North America', '145.57': 'Brazil', '145.175': 'Australia',
    '144.575': 'New Zealand', '144.66': 'Japan', '145.825': 'Space station',
};
const BANDS = Object.keys(REGIONS);
const PAGE = {
    api: '/api/aprs', ws: '/ws/aprs', bandKey: 'aprs-region',
    onStatus, channelHz: band => band * 1e6, channelUnder: () => null,
    nearHz: 200e3, nearTick: 50e3, tuneText: band => `${Number(band).toFixed(3)} MHz`,
    known: () => [],
    stopped: showList,
};
// The most common of the symbols that stations choose; the first character is the table
const SYMBOLS = {
    '/!': ['🚓', 'Police'], '/#': ['📶', 'Repeater'], '/&': ['🌐', 'Internet gateway'], "/'": ['🛩️', 'Small aircraft'],
    '/-': ['🏠', 'House'], '/<': ['🏍️', 'Motorcycle'], '/=': ['🚆', 'Train'], '/>': ['🚗', 'Car'], '/C': ['🛶', 'Canoe'],
    '/F': ['🚜', 'Tractor'], '/O': ['🎈', 'Balloon'], '/P': ['🚓', 'Police'], '/R': ['🚐', 'Camper'], '/S': ['🚀', 'Space'],
    '/U': ['🚌', 'Bus'], '/X': ['🚁', 'Helicopter'], '/Y': ['⛵', 'Sailing boat'], '/[': ['🚶', 'Person'],
    '/^': ['✈️', 'Aircraft'], '/_': ['🌦️', 'Weather station'], '/a': ['🚑', 'Ambulance'], '/b': ['🚲', 'Bicycle'],
    '/f': ['🚒', 'Fire engine'], '/j': ['🚙', 'Jeep'], '/k': ['🚚', 'Truck'], '/n': ['📍', 'Node'], '/r': ['📡', 'Antenna'],
    '/s': ['🚤', 'Boat'], '/u': ['🚛', 'Truck'], '/v': ['🚐', 'Van'], '/y': ['🏠', 'House with antenna'],
};
const OTHER_TABLES = {                              // also with a letter or digit on top
    '#': SYMBOLS['/#'], '&': SYMBOLS['/&'], '_': SYMBOLS['/_'], '>': SYMBOLS['/>'], '-': SYMBOLS['/-'],
    's': ['🚢', 'Ship'], 'k': SYMBOLS['/k'], 'u': SYMBOLS['/u'], 'v': SYMBOLS['/v'], '^': SYMBOLS['/^'],
    'O': SYMBOLS['/O'], 'n': SYMBOLS['/n'], 'r': SYMBOLS['/r'], 'j': SYMBOLS['/j'], 'S': ['🛰️', 'Satellite'],
};
const COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
const WEATHER = {
    temperature_C: ['Temperature', '°C'], humidity: ['Humidity', '%'], pressure_hPa: ['Pressure', 'hPa'],
    wind_km_h: ['Wind', 'km/h'], gust_km_h: ['Gusts', 'km/h'], wind_deg: ['Wind from', ''],
    rain_hour_mm: ['Rain, last hour', 'mm'], rain_day_mm: ['Rain, 24 hours', 'mm'],
};

let channel = BANDS.includes(localStorage.getItem(PAGE.bandKey)) ? localStorage.getItem(PAGE.bandKey) : BANDS[0];
let stations = [];                                  // the latest first
let version = -1;
let selected = null;                                // name of a station
let map, trackLayer;
let moved = false;                                  // the user chose what the map shows
const markers = new Map();                          // name -> marker

const nameOf = band => `${Number(band).toFixed(3)} MHz`;       // for the waterfall
const symbolOf = ({ symbol }) => (symbol && (SYMBOLS[symbol] || (symbol[0] !== '/' && OTHER_TABLES[symbol[1]]))) || ['📍', 'Station'];
const compass = degrees => COMPASS[Math.round(degrees / 45) % 8];

function ago(time) {
    const seconds = Math.max(0, (Date.now() - new Date(time)) / 1000);
    if (seconds < 60) return 'just now';
    if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
    return `${Math.floor(seconds / 3600)} h ago`;
}

/** One line that says the most about a station. */
function brief(station) {
    if (station.weather?.temperature_C !== undefined) return `${station.weather.temperature_C} °C`;
    if (station.speed_km_h) return `${station.speed_km_h} km/h${station.course === undefined ? '' : ` ${compass(station.course)}`}`;
    return station.comment || station.status || (station.message && `To ${station.for}: ${station.message}`) || symbolOf(station)[1];
}

// --- Map -------------------------------------------------------------------

function initMap() {
    map = L.map('map', { zoomControl: false, worldCopyJump: true });
    L.control.zoom({ position: 'bottomright' }).addTo(map);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', maxZoom: 18,
    }).addTo(map);
    map.attributionControl.setPrefix(false);
    trackLayer = L.layerGroup().addTo(map);
    const view = JSON.parse(localStorage.getItem('aprs-view') || 'null');
    map.setView(...(view || [[30, 5], 2]));
    moved = !!view;
    const byUser = () => { moved = true; };
    map.on('dragstart', byUser);
    $('map').addEventListener('wheel', byUser, { passive: true });
    map.on('moveend', () => {
        if (!moved) return;
        const { lat, lng } = map.getCenter();
        localStorage.setItem('aprs-view', JSON.stringify([[lat, lng], map.getZoom()]));
    });
    map.on('click', () => select(null));
    new ResizeObserver(() => map.invalidateSize()).observe($('map-box'));
}

function showMarkers() {
    const placed = stations.filter(({ lat }) => lat !== undefined);
    const names = new Set(placed.map(({ name }) => name));
    for (const [name, marker] of markers) {
        if (!names.has(name)) { marker.remove(); markers.delete(name); }
    }
    for (const station of placed) {
        const { name, lat, lon } = station;
        const key = `${station.symbol} ${name === selected}`;
        let marker = markers.get(name);
        if (!marker) {
            marker = L.marker([lat, lon], { keyboard: false }).addTo(map).on('click', () => select(name));
            markers.set(name, marker);
        }
        marker.setLatLng([lat, lon]);
        if (marker.key !== key) {
            marker.key = key;
            marker.setIcon(L.divIcon({
                className: `aprs-marker${name === selected ? ' selected' : ''}`, iconSize: [30, 30],
                html: h('div', {}, h('b', {}, symbolOf(station)[0]), h('span', {}, name)),
            }));
            marker.setZIndexOffset(name === selected ? 1000 : 0);
        }
    }
    if (!moved && placed.length) map.fitBounds(placed.map(({ lat, lon }) => [lat, lon]), { padding: [60, 60], maxZoom: 10 });
}

// --- List and details --------------------------------------------------------

function stationRow(station) {
    const row = h('button', { className: 'row', onclick: () => select(station.name, true) },
        h('span', { className: 'name' }, `${symbolOf(station)[0]}\u2002${station.name}`),
        h('span', { className: 'right' }, ago(station.time)),
        h('span', { className: 'line2' }, brief(station)),
        h('span', { className: 'right line2' }, `${station.packets} packet${station.packets === 1 ? '' : 's'}`));
    row.classList.toggle('selected', station.name === selected);
    return row;
}

function showList() {
    const count = stations.length;
    $('name').textContent = count ? `${count} station${count === 1 ? '' : 's'} heard` : 'No stations heard yet';
    $('tuned-note').textContent = listening ? 'Fixed stations often send only once in 10 to 30 minutes' : '';
    $('channels').replaceChildren(...(count ? stations.map(stationRow)
        : [h('p', { className: 'empty' }, 'Radio amateurs appear here as soon as they are heard. An antenna outside or at a window helps a lot.')]));
}

function select(name, center = false) {
    if (BANDS.includes(name)) return;               // the flag above the waterfall
    selected = name;
    const station = stations.find(each => each.name === name);
    if (center && station?.lat !== undefined) {
        moved = true;
        map.setView([station.lat, station.lon], Math.max(map.getZoom(), 10), { animate: false });
        // Next to the details, or below them on a phone
        if (map.getSize().x > 700) map.panBy([170, 0], { animate: false });
        else map.panBy([0, -map.getSize().y * 0.3], { animate: false });
    }
    showList();
    showMarkers();
    showStation();
}

async function showStation() {
    const name = selected;
    const station = name && await getJson(`/api/aprs/station?name=${encodeURIComponent(name)}`).catch(() => null);
    if (name !== selected) return;
    $('station').hidden = !station;
    trackLayer.clearLayers();
    if (!station) return;
    $('station-name').textContent = station.name;
    $('station-note').textContent = [symbolOf(station)[1], station.by && `sent by ${station.by}`, ago(station.time)].filter(Boolean).join(', ');
    const text = [station.comment, station.status, station.message && `To ${station.for}: ${station.message}`].filter(Boolean);
    $('station-text').hidden = !text.length;
    $('station-text').textContent = text.join('\n');
    const facts = [
        station.lat !== undefined && ['Position', `${station.lat.toFixed(4)}, ${station.lon.toFixed(4)}${station.rounded ? ' (rounded)' : ''}`],
        station.speed_km_h !== undefined && ['Speed', `${station.speed_km_h} km/h${station.course === undefined ? '' : ` ${compass(station.course)}`}`],
        station.altitude_m !== undefined && ['Altitude', `${station.altitude_m} m`],
        ...Object.entries(station.weather || {}).map(([key, value]) =>
            [WEATHER[key][0], key === 'wind_deg' ? compass(value) : `${value} ${WEATHER[key][1]}`]),
        ['Received', station.via ? `through ${station.via}` : 'directly'],
        ['Packets', station.packets],
    ].filter(Boolean);
    $('facts').replaceChildren(...facts.map(([label, value]) => h('div', {}, h('dt', {}, label), h('dd', {}, String(value)))));
    $('packets').replaceChildren(...station.raw.map(({ time, text }) =>
        h('li', {}, h('time', {}, new Date(time).toLocaleTimeString()), ` ${text}`)));
    if (station.track.length > 1) {
        L.polyline(station.track.map(([lat, lon]) => [lat, lon]), { color: '#e76624', weight: 3 }).addTo(trackLayer);
    }
}

async function onStatus(status) {
    joinReception(status, BANDS);
    $('bands').value = channel;
    if (status.version !== version) {
        version = status.version;
        const reply = await getJson('/api/aprs/stations').catch(() => null);
        if (!reply) version = -1;                   // try again with the next status
        else if (reply.version >= version) {
            ({ stations } = reply);
            showList();
            showMarkers();
            if (selected) showStation();
        }
    }
    if (!listening) return;
    if (!status.playing) {
        if (status.error) stop(status.error);
        return;
    }
    if (!status.spectrum || status.band_mhz !== Number(channel)) return;
    expectSamples();
    addSpectrum(status.spectrum);
    if ($('status-text').textContent !== 'Receiving') {
        showState('Receiving', 'good');
        showList();
    }
}

$('bands').append(...BANDS.map(band => h('option', { value: band }, `${REGIONS[band]}, ${PAGE.tuneText(band)}`)));
$('bands').value = channel;
$('bands').onchange = () => {
    channel = $('bands').value;
    localStorage.setItem(PAGE.bandKey, channel);
    rows = [];
    paint();
    if (listening) tune();
};
$('station-close').onclick = () => select(null);
setInterval(showList, 30000);                       // the times
initMap();
showList();
startPage();
