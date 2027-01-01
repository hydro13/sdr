'use strict';

// Aircraft page. Live aircraft arrive over a WebSocket; everything else
// (antenna, trails, range, history, statistics, alerts) comes from /api/adsb.
// Aircraft of adsb.fi are only drawn on the map. The list, the trails and all
// numbers are about what this receiver hears.

// --- Helpers ---------------------------------------------------------------

const $ = id => document.getElementById(id);

/** Create an element; strings become text, never HTML. */
function h(tag, properties = {}, ...children) {
    const element = document.createElement(tag);
    Object.entries(properties).forEach(([name, value]) => {
        if (name.startsWith('aria-') || name === 'role') element.setAttribute(name, value);
        else element[name] = value;
    });
    element.append(...children.filter(child => child != null));
    return element;
}

function svg(tag, attributes = {}, ...children) {
    const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.entries(attributes).forEach(([name, value]) => element.setAttribute(name, value));
    element.append(...children);
    return element;
}

function setText(element, value) {
    const text = String(value ?? '');
    if (element.textContent !== text) element.textContent = text;
}

async function api(path, body) {
    const options = body === undefined ? {} : {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    };
    const response = await fetch(path, options);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return response.json();
}

/** Run an action the user asked for, and say so when it fails. */
async function attempt(action, message) {
    try {
        return await action();
    } catch (error) {
        console.error(error);
        toast(message, 'Check that the receiver computer is on, then try again.', true);
    }
}

const number = value => Math.round(value).toLocaleString('en');
const compact = value => value.toLocaleString('en', { notation: 'compact', maximumFractionDigits: 1 });
const clock = time => new Date(time * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const day = time => new Date(time * 1000).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
const shortDay = time => new Date(time * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const compass = bearing => ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][Math.round(bearing / 45) % 8];
const kilometers = km => km < 10 ? `${km.toFixed(1)} km` : `${number(km)} km`;

const RAD = Math.PI / 180;
const METERS_PER_DEGREE = 111195;
const KNOT = 0.514444;               // m/s

/** Distance in km and bearing in degrees between two [lat, lon]. */
function distanceAndBearing(a, b) {
    const [lat1, lon1, lat2, lon2] = [...a, ...b].map(value => value * RAD);
    const half = Math.sin((lat2 - lat1) / 2) ** 2
        + Math.cos(lat1) * Math.cos(lat2) * Math.sin((lon2 - lon1) / 2) ** 2;
    const bearing = Math.atan2(
        Math.sin(lon2 - lon1) * Math.cos(lat2),
        Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(lon2 - lon1));
    return { km: 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(half))), bearing: (bearing / RAD + 360) % 360 };
}

/** The [lat, lon] at a distance and bearing from another one. */
function destination([lat, lon], km, bearing) {
    const angle = km / 6371;
    const lat1 = lat * RAD;
    const lat2 = Math.asin(Math.sin(lat1) * Math.cos(angle)
        + Math.cos(lat1) * Math.sin(angle) * Math.cos(bearing * RAD));
    const lon2 = lon * RAD + Math.atan2(
        Math.sin(bearing * RAD) * Math.sin(angle) * Math.cos(lat1),
        Math.cos(angle) - Math.sin(lat1) * Math.sin(lat2));
    return [lat2 / RAD, lon2 / RAD];
}

/** Color for an altitude in feet: orange near the ground, green, blue, then pink. */
function altitudeColor(altitude, onGround = false) {
    if (onGround) return '#9aa0a6';
    if (altitude == null) return '#d0d3d6';
    const feet = Math.min(Math.max(altitude, 0), 42000);
    const hue = feet < 10000 ? 25 + feet / 10000 * 115 : 140 + (feet - 10000) / 32000 * 180;
    return `hsl(${Math.round(hue / 4) * 4} 85% 60%)`;
}

const SHAPES = {
    jet: 'M21,16v-2l-8-5V3.5C13,2.67,12.33,2,11.5,2S10,2.67,10,3.5V9l-8,5v2l8-2.5V19l-2,1.5V22l3.5-1l3.5,1v-1.5L13,19v-5.5L21,16z',
    light: 'M12,2.5c-.9,0-1.3,1-1.4,2.5L10.4,8H2v2.6l8.4,1.2.7,7L8.5,20.2v1.5L12,21l3.5.7v-1.5l-2.6-1.4.7-7L22,10.600V8h-8.400L13.400,5C13.300,3.500,12.900,2.500,12,2.500z',
    helicopter: 'M4.300,2.900L2.900,4.300L8.900,10.300C8.700,11,8.700,12,9,13L11.200,16v4H9v1.700h6V20h-2.200v-4L15,13c.3-1,.3-2,.1-2.700l6-6L19.700,2.900L13.800,8.800a3,3,0,0,0-3.600,0z'
};

function shapeOf(ac) {
    const shape = ac.shape || '';
    if (shape[0] === 'H' || (!shape && ac.category === 'A7')) return 'helicopter';
    if (/^.[12]P/.test(shape) || (!shape && /^(A1|B[1-4])$/.test(ac.category || ''))) return 'light';
    return 'jet';
}

// --- State -----------------------------------------------------------------

const settings = {
    dark: true, labels: true, rings: true, network: true, trails: 'all', sort: 'distance', sound: false,
    seenAlert: null, view: null, ...JSON.parse(localStorage.getItem('adsb') || '{}')
};
const saveSettings = () => localStorage.setItem('adsb', JSON.stringify(settings));

let map;
let receiver = null;              // [lat, lon] of the antenna
let mode = null;                  // gateway, serial or replay
let connected = false;
let messageRate = null;
let latest = {};                  // icao -> newest data of each listed aircraft
let network = {};                 // icao -> aircraft from adsb.fi
let selected = null;              // icao of the live aircraft in the card
let pastFlight = null;            // stored flight in the card
let following = false;
let followFrom = 0;
let currentView = 'aircraft';

const hasPosition = ac => ac.latitude != null && ac.longitude != null;
/**
 * Newest data of an aircraft. What this receiver hears comes first, except a
 * position so old that the marker stands still while adsb.fi has a newer one.
 */
function known(icao) {
    const own = latest[icao], other = network[icao];
    if (own && other && (!hasPosition(own) || own.position_age > MAX_ESTIMATE_SECONDS)) return other;
    return own || other;
}
const title = ac => ac.callsign || ac.registration || ac.icao;
/** Second line of a list row: the best that the title does not already say. */
const subtitle = ac => ac.operator || (ac.callsign && ac.registration) || ac.type_name || ac.icao;
const now = () => performance.now() / 1000;

// --- Map -------------------------------------------------------------------

let trailLayer, rangeLayer, ringLayer, flightLayer, antennaMarker, canvas;

function initMap() {
    map = L.map('map', { zoomControl: false, worldCopyJump: true });
    L.control.zoom({ position: 'bottomright' }).addTo(map);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 18
    }).addTo(map);
    map.attributionControl.setPrefix(false);
    canvas = L.canvas({ padding: 0.3 });
    [rangeLayer, ringLayer, trailLayer, flightLayer] = [0, 0, 0, 0].map(() => L.layerGroup().addTo(map));

    map.setView(...(settings.view || [[52.1, 5.3], 7]));
    // Leaflet animates the markers itself while zooming
    map.on('zoomstart', () => { zooming = true; });
    map.on('zoomend', () => { zooming = false; });
    map.on('moveend', () => {
        if (following) return;
        const center = map.getCenter();
        settings.view = [[center.lat, center.lng], map.getZoom()];
        saveSettings();
    });
    map.on('dragstart', () => setFollowing(false));
    map.on('click', event => { if (!placing) select(null); else movePlaceMarker(event.latlng); });
}

function applySettings() {
    $('map').classList.toggle('dark', settings.dark);
    document.querySelectorAll('[data-setting]').forEach(input => {
        if (input.type === 'checkbox') input.checked = settings[input.dataset.setting];
        else input.value = settings[input.dataset.setting];
    });
    $('sort').value = settings.sort;
    $('alert-sound').checked = settings.sound;
    Object.values(planes).forEach(updateLook);
    Object.keys(trails).forEach(drawTrail);
    drawRings();
    showNetworkStatus();
}

function drawRings() {
    ringLayer.clearLayers();
    antennaMarker?.remove();
    antennaMarker = null;
    if (!receiver) return;
    antennaMarker = L.marker(receiver, {
        icon: L.divIcon({ className: 'antenna', iconSize: [16, 16] }), title: 'Your antenna', zIndexOffset: -1000
    }).addTo(map);
    if (!settings.rings) return;
    [50, 100, 200, 300, 400].forEach(km => {
        L.polygon(Array.from({ length: 90 }, (_, i) => destination(receiver, km, i * 4)), {
            renderer: canvas, color: '#8d949c', weight: 1, opacity: 0.6, fill: false, interactive: false
        }).addTo(ringLayer);
        L.marker(destination(receiver, km, 0), {
            interactive: false,
            icon: L.divIcon({ className: 'ring-label', iconSize: [60, 16], html: h('span', {}, `${km} km`) })
        }).addTo(ringLayer);
    });
}

// --- Smooth movement -------------------------------------------------------
// Between two received positions an aircraft is moved along its heading at its
// ground speed. When a new position differs from that estimate, the difference
// fades out instead of making the marker jump.

const MAX_ESTIMATE_SECONDS = 30;     // then the marker waits, faded
const CORRECTION_SECONDS = 0.5;      // time constant of the fade-out
const MAX_CORRECTION_METERS = 3000;  // larger differences do jump

const planes = {};                   // icao -> marker, its elements and its motion
let zooming = false;

function updateMotion(plane, ac) {
    const time = now();
    const old = plane.motion;
    const moving = ac.position_age != null && ac.speed != null && ac.heading != null;
    const motion = {
        lat: ac.latitude,
        lon: ac.longitude,
        time: time - (ac.position_age || 0),
        speed: moving ? ac.speed * KNOT : 0,
        heading: ac.heading || 0,
        live: ac.position_age != null,
        offset: [0, 0],
        offsetTime: time
    };
    if (old) {
        const samePosition = old.lat === motion.lat && old.lon === motion.lon;
        // The age arrives with varying network delay; the smallest delay is the best estimate
        if (samePosition && Math.abs(old.time - motion.time) < 1) {
            motion.time = Math.min(old.time, motion.time);
        }
        if (samePosition && old.time === motion.time
            && old.speed === motion.speed && old.heading === motion.heading) {
            return;
        }
        const shown = estimate(old, time);
        const expected = estimate(motion, time);
        const offset = [shown[0] - expected[0], shown[1] - expected[1]];
        const meters = METERS_PER_DEGREE * Math.hypot(offset[0], offset[1] * Math.cos(motion.lat * RAD));
        if (meters <= MAX_CORRECTION_METERS) motion.offset = offset;
    }
    plane.motion = motion;
}

/** Estimated [lat, lon] at a time in seconds. */
function estimate(motion, time) {
    const seconds = Math.min(Math.max(time - motion.time, 0), MAX_ESTIMATE_SECONDS);
    const degrees = motion.speed * seconds / METERS_PER_DEGREE;
    const heading = motion.heading * RAD;
    const fade = Math.exp(-(time - motion.offsetTime) / CORRECTION_SECONDS);
    return [
        motion.lat + degrees * Math.cos(heading) + motion.offset[0] * fade,
        motion.lon + degrees * Math.sin(heading) / Math.cos(motion.lat * RAD) + motion.offset[1] * fade
    ];
}

function animate() {
    requestAnimationFrame(animate);
    if (zooming) return;
    const time = now();
    Object.values(planes).forEach(plane => {
        // There can be hundreds of these, and they are small: fewer steps will do
        if (plane.network && plane.icao !== selected && time - plane.drawn < 0.15) return;
        plane.drawn = time;
        const position = L.latLng(estimate(plane.motion, time));
        plane.marker.setLatLng(position);

        // Leaflet rounds to whole pixels; the icon itself makes up the rest,
        // otherwise slow markers visibly step
        const exact = map.project(position).subtract(map.getPixelOrigin());
        const rest = exact.subtract(exact.round());
        plane.svg.style.transform =
            `translate(${rest.x.toFixed(2)}px, ${rest.y.toFixed(2)}px) rotate(${plane.motion.heading}deg)`;
        const lost = plane.motion.live && time - plane.motion.time > MAX_ESTIMATE_SECONDS;
        const opacity = lost ? 0.45 : 1;
        if (plane.marker.options.opacity !== opacity) plane.marker.setOpacity(opacity);
    });
    if (following && planes[selected] && time > followFrom) {
        const delta = map.latLngToContainerPoint(planes[selected].marker.getLatLng())
            .subtract(map.getSize().divideBy(2)).round();
        if (delta.x || delta.y) map.panBy(delta, { animate: false });
    }
    animatePlayer(time);
}

// --- Aircraft on the map ---------------------------------------------------

function createIcon(shape) {
    const path = svg('path');
    const image = svg('svg', { viewBox: '0 0 24 24' }, path);
    const tag = h('span', { className: 'tag' });
    const root = h('div', { className: 'plane' }, image, tag);
    path.setAttribute('d', SHAPES[shape]);
    return { root, path, svg: image, tag };
}

function addMarker(icon, position) {
    return L.marker(position, {
        icon: L.divIcon({ className: '', html: icon.root, iconSize: [30, 30] }), keyboard: false
    }).addTo(map);
}

function updatePlane(ac) {
    let plane = planes[ac.icao];
    if (!plane) {
        const icon = createIcon(shapeOf(ac));
        plane = planes[ac.icao] = { ...icon, icao: ac.icao, marker: addMarker(icon, [ac.latitude, ac.longitude]) };
        plane.marker.on('click', event => {
            L.DomEvent.stopPropagation(event);
            select(ac.icao);
        });
    }
    updateMotion(plane, ac);
    updateLook(plane);
}

function updateLook(plane) {
    const ac = known(plane.icao);
    if (!ac) return;
    const color = altitudeColor(ac.altitude, ac.on_ground);
    plane.network = Boolean(ac.network);
    plane.path.setAttribute('d', SHAPES[shapeOf(ac)]);
    plane.path.setAttribute('fill', color);
    plane.path.style.stroke = plane.network ? color : '';
    plane.root.classList.toggle('network', plane.network);
    plane.marker.setZIndexOffset(plane.network ? -500 : 0);
    setText(plane.tag, (settings.labels && !plane.network) || plane.icao === selected ? title(ac) : '');
    plane.root.classList.toggle('selected', plane.icao === selected);
    plane.root.classList.toggle('emergency', Boolean(ac.emergency));
}

function removePlane(icao) {
    planes[icao].marker.remove();
    delete planes[icao];
}

// --- Trails ----------------------------------------------------------------
// Points are [time, lat, lon, altitude, speed, heading]

const TRAIL_GAP = 120;               // s without positions is drawn dashed
const trails = {};                   // icao -> { points, layer, tail }

/** Draw a track, colored by altitude, as few lines as possible. */
function drawTrack(points, layer, style) {
    let line = null, lineColor = null;
    for (let i = 1; i < points.length; i++) {
        const [from, to] = [points[i - 1], points[i]];
        const gap = to[0] - from[0] > TRAIL_GAP;
        const color = altitudeColor(to[3]) + (gap ? ' gap' : '');
        if (line && color === lineColor) {
            line.push([to[1], to[2]]);
            continue;
        }
        line = [[from[1], from[2]], [to[1], to[2]]];
        lineColor = color;
        const path = line;
        drawTrack.pending.push(() => L.polyline(path, {
            renderer: canvas, interactive: false, color: color.replace(' gap', ''),
            lineCap: 'butt',
            dashArray: gap ? '3 7' : null, ...style
        }).addTo(layer));
    }
    drawTrack.pending.splice(0).forEach(add => add());
}
drawTrack.pending = [];

function trailStyle(icao) {
    if (icao === selected) return { weight: 3, opacity: 0.95 };
    return settings.trails === 'all' && !pastFlight ? { weight: 2, opacity: 0.6 } : null;
}

function drawTrail(icao) {
    const trail = trails[icao];
    trail.layer.clearLayers();
    trail.tail = null;
    const style = settings.trails === 'none' ? null : trailStyle(icao);
    if (!style) return;
    drawTrack(trail.points, trail.layer, style);
    const last = trail.points.at(-1);
    if (last && planes[icao]) {
        trail.tail = L.polyline([[last[1], last[2]]], {
            renderer: canvas, interactive: false, color: altitudeColor(last[3]), ...style
        }).addTo(trail.layer);
    }
}

function setTrail(icao, points) {
    trails[icao]?.layer.remove();
    trails[icao] = { points, layer: L.layerGroup().addTo(trailLayer), tail: null };
    drawTrail(icao);
}

function extendTrail(ac) {
    if (!trails[ac.icao]) setTrail(ac.icao, []);
    const trail = trails[ac.icao];
    const last = trail.points.at(-1);
    const time = Date.now() / 1000 - (ac.position_age || 0);
    if (last) {
        if (last[1] === ac.latitude && last[2] === ac.longitude) return;
        const turned = Math.abs(((ac.heading || 0) - (last[5] || 0) + 540) % 360 - 180);
        const climbed = Math.abs((ac.altitude || 0) - (last[3] || 0));
        const elapsed = time - last[0];
        if (elapsed < 4 || (elapsed < 30 && turned < 2 && climbed < 200)) return;
    }
    trail.points.push([time, ac.latitude, ac.longitude, ac.on_ground ? 0 : ac.altitude, ac.speed, ac.heading]);
    drawTrail(ac.icao);
}

/** The line from the last trail point to the moving icon. */
function updateTails() {
    if (zooming) return;
    Object.entries(trails).forEach(([icao, trail]) => {
        const last = trail.points.at(-1);
        // A position from adsb.fi is not part of what was received here
        if (trail.tail && planes[icao] && !planes[icao].network) {
            trail.tail.setLatLngs([[last[1], last[2]], planes[icao].marker.getLatLng()]);
        }
    });
}

function removeTrail(icao) {
    trails[icao].layer.remove();
    delete trails[icao];
}

async function loadTrails() {
    const stored = await api('/api/adsb/trails');
    if (mode === 'replay') return;
    Object.entries(stored).forEach(([icao, points]) => {
        if (latest[icao] && points.length) setTrail(icao, points);
    });
}

// --- Live data -------------------------------------------------------------

let socket = null;
let firstData = true;

function connect() {
    socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/adsb`);
    socket.onopen = () => {
        connected = true;
        firstData = true;
        showStatus();
    };
    socket.onmessage = event => receive(JSON.parse(event.data));
    socket.onclose = () => {
        connected = false;
        showStatus();
        setTimeout(connect, 3000);
    };
}

function receive(data) {
    if (mode !== data.mode) {
        mode = data.mode;
        loadNetwork();
        Object.keys(trails).forEach(removeTrail);
        document.querySelectorAll('[name=mode]').forEach(input => { input.checked = input.value === mode; });
    }
    messageRate = data.messages_per_second;
    latest = byIcao(data.aircraft);

    data.aircraft.filter(hasPosition).forEach(ac => {
        if (known(ac.icao) === ac) updatePlane(ac);
        if (mode !== 'replay') extendTrail(ac);
    });
    removeOldPlanes();
    Object.keys(trails).filter(icao => !latest[icao] && icao !== selected).forEach(removeTrail);

    if (firstData) {
        firstData = false;
        loadTrails().catch(console.error);
        if (!settings.view && !receiver) showAllPlanes();
    }
    if (data.last_alert > (settings.seenAlert ?? 0)) checkAlerts(data.last_alert);
    showStatus();
    updateList();
    if (selected) updateCard();
}

/** Index a list of aircraft, and add where they are seen from the antenna. */
function byIcao(aircraft) {
    return Object.fromEntries(aircraft.map(ac => {
        if (receiver && hasPosition(ac)) {
            ac.from = distanceAndBearing(receiver, [ac.latitude, ac.longitude]);
        }
        return [ac.icao, ac];
    }));
}

function removeOldPlanes() {
    Object.keys(planes).filter(icao => !known(icao) || !hasPosition(known(icao))).forEach(removePlane);
}

// --- Aircraft from adsb.fi -------------------------------------------------
// The server asks adsb.fi, once for all browsers, when a page asks the server.

const networkWanted = () => settings.network && mode !== null && mode !== 'replay';
let networkTimer = null;
let networkRequest = 0;
let networkAvailable = null;        // null until the first answer
let networkCredited = false;        // adsb.fi is named on the map

async function loadNetwork() {
    clearTimeout(networkTimer);
    const request = ++networkRequest;
    let data = { available: null, aircraft: [] }, wait = 5;
    if (networkWanted() && !document.hidden) {
        try {
            data = await api('/api/adsb/network');
            wait = data.interval;
        } catch (error) {
            console.error(error);
            data.available = false;
        }
        if (request !== networkRequest) return;
    }
    networkAvailable = data.available;
    data.aircraft.forEach(ac => { ac.network = true; });
    network = byIcao(data.aircraft);
    data.aircraft.filter(ac => known(ac.icao) === ac).forEach(updatePlane);
    removeOldPlanes();
    Object.values(planes).forEach(updateLook);
    showNetworkStatus();
    if (selected) updateCard();
    if (networkWanted() && !document.hidden) networkTimer = setTimeout(loadNetwork, wait * 1000);
}

function showNetworkStatus() {
    if (!map) return;
    $('legend-network').hidden = !networkWanted();
    if (networkWanted() !== networkCredited) {
        networkCredited = networkWanted();
        map.attributionControl[networkCredited ? 'addAttribution' : 'removeAttribution'](
            'Aircraft: <a href="https://adsb.fi" target="_blank" rel="noopener">adsb.fi</a>');
    }
    setText($('network-status'), !settings.network ? 'Shows what other receivers around Brussels hear.'
        : mode === 'replay' ? 'Not shown with the stored log.'
            : networkAvailable === false ? 'adsb.fi does not answer right now. Trying again.'
                : 'Outlined aircraft are heard by others. They do not count in your list, history, range or statistics.');
}

function showAllPlanes() {
    const positions = Object.values(planes).map(plane => plane.marker.getLatLng());
    if (positions.length) map.fitBounds(L.latLngBounds(positions).pad(0.2), { maxZoom: 9 });
}

function showStatus() {
    const count = Object.keys(latest).length;
    let text = 'Not connected';
    if (connected) {
        text = `${count} aircraft`;
        if (mode === 'gateway') text += ` · ${messageRate < 10 ? messageRate : number(messageRate)} msg/s`;
        else if (mode) text += mode === 'serial' ? ' · PortaPack' : ' · stored log';
    }
    setText($('status-text'), text);
    $('status-dot').className = !connected ? 'bad' : mode === 'gateway' && messageRate > 0 ? 'good' : '';
    document.title = connected ? `${count} aircraft` : 'Aircraft';
}

// --- List ------------------------------------------------------------------
// Rows are kept and only changed texts are written. Updates arrive many times
// per second; rebuilding the list would swallow clicks.

const rows = {};
let sortedAt = 0;

function climbText(ac) {
    if (ac.on_ground || !ac.vertical_rate || Math.abs(ac.vertical_rate) < 200) return '';
    return ac.vertical_rate > 0 ? ' ↑' : ' ↓';
}

const altitudeText = ac => ac.on_ground ? 'On ground' : ac.altitude == null ? '–' : `${number(ac.altitude)} ft`;

function createRow(icao) {
    const path = svg('path');
    const cell = name => h('span', { className: name });
    const row = {
        path,
        name: document.createTextNode(''), kind: h('small'), badge: h('span'),
        operator: cell('line2'), distance: cell('right'), altitude: cell('right line2')
    };
    row.element = h('button', { className: 'row', onclick: () => select(icao) },
        h('span', { className: 'icon' }, svg('svg', { viewBox: '0 0 24 24' }, path)),
        h('span', { className: 'name' }, row.name, row.kind, row.badge),
        row.distance, row.operator, row.altitude);
    row.element.onpointerenter = () => planes[icao]?.root.classList.add('hover');
    row.element.onpointerleave = () => planes[icao]?.root.classList.remove('hover');
    return rows[icao] = row;
}

function updateList() {
    if (currentView !== 'aircraft') return;
    const wanted = $('filter').value.trim().toLowerCase();
    const shown = Object.values(latest).filter(ac => !wanted
        || [ac.icao, ac.callsign, ac.registration, ac.type, ac.type_name, ac.operator]
            .some(value => value?.toLowerCase().includes(wanted)));
    const visible = new Set(shown.map(ac => ac.icao));
    Object.keys(rows).filter(icao => !visible.has(icao)).forEach(icao => {
        rows[icao].element.remove();
        delete rows[icao];
    });

    let added = false;
    shown.forEach(ac => {
        if (!rows[ac.icao]) added = true;
        const row = rows[ac.icao] || createRow(ac.icao);
        row.path.setAttribute('d', SHAPES[shapeOf(ac)]);
        row.path.setAttribute('fill', altitudeColor(ac.altitude, ac.on_ground));
        setText(row.name, title(ac));
        setText(row.kind, ac.type);
        const badge = ac.emergency ? 'Emergency' : ac.military ? 'Military' : ac.favourite ? '★' : '';
        setText(row.badge, badge);
        row.badge.className = badge ? `badge ${ac.emergency ? 'critical' : ''}` : '';
        setText(row.operator, subtitle(ac));
        setText(row.distance, ac.from ? `${kilometers(ac.from.km)} ${compass(ac.from.bearing)}`
            : hasPosition(ac) ? '' : 'No position');
        setText(row.altitude, altitudeText(ac) + climbText(ac));
        row.element.classList.toggle('selected', ac.icao === selected);
    });
    $('aircraft-empty').hidden = shown.length > 0;
    setText($('aircraft-empty'), wanted ? 'No aircraft match the filter.'
        : mode === 'replay' ? 'The stored log has no aircraft.' : 'No aircraft in range right now.');

    // Do not move rows under the mouse pointer
    const list = $('aircraft-list');
    if (added || (now() - sortedAt > 2 && !list.matches(':hover'))) sortList(shown);
}

function sortList(shown = Object.values(latest).filter(ac => rows[ac.icao])) {
    sortedAt = now();
    const last = Number.MAX_VALUE;
    const order = {
        distance: (a, b) => (a.from?.km ?? last) - (b.from?.km ?? last) || a.icao.localeCompare(b.icao),
        altitude: (a, b) => (b.altitude ?? -1) - (a.altitude ?? -1) || a.icao.localeCompare(b.icao),
        callsign: (a, b) => title(a).localeCompare(title(b))
    }[settings.sort];
    const list = $('aircraft-list');
    shown.sort(order).forEach((ac, index) => {
        const element = rows[ac.icao].element;
        if (list.children[index] !== element) list.insertBefore(element, list.children[index] || null);
    });
}

// --- Selected aircraft -----------------------------------------------------

let card = null;

function select(icao) {
    const previous = selected;
    selected = icao;
    if (pastFlight) {
        pastFlight = null;
        flightLayer.clearLayers();
        Object.keys(trails).forEach(drawTrail);
    }
    stopPlayer();
    [previous, icao].forEach(each => {
        if (planes[each]) updateLook(planes[each]);
        if (trails[each]) drawTrail(each);
        rows[each]?.element.classList.toggle('selected', each === selected);
    });
    if (previous && !latest[previous] && trails[previous]) removeTrail(previous);
    setFollowing(false);
    $('card').hidden = !icao;
    if (!icao) return;
    buildCard(known(icao));
    updateCard();
    if (planes[icao]) setFollowing(true);
    if (mode === 'replay') loadStoredTrack(icao);
}

function setFollowing(on) {
    following = on;
    map.options.scrollWheelZoom = on ? 'center' : true;
    card?.follow?.setAttribute('aria-pressed', on);
    if (on && planes[selected]) {
        followFrom = now() + 0.6;
        map.panTo(planes[selected].marker.getLatLng(), { animate: true, duration: 0.5 });
    }
}

async function loadStoredTrack(icao) {
    const result = await attempt(() => api(`/api/aircraft/${icao}/track`), 'The track could not be loaded');
    if (!result?.track || selected !== icao) return;
    setTrail(icao, result.track.map(point => [
        new Date(point.timestamp).getTime() / 1000, point.lat, point.lon, point.altitude, point.speed, point.heading]));
    updateCard();
}

function field(name, wide = false) {
    const value = h('span'), note = h('small');
    return { element: h('div', { className: wide ? 'wide' : '' }, h('dt', {}, name), h('dd', {}, value, note)), value, note };
}

function setField(target, value, note = '') {
    setText(target.value, value ?? '–');
    setText(target.note, note);
}

function cardTop(name, close, ...buttons) {
    return h('div', { className: 'top' }, name, ...buttons,
        h('button', { onclick: close, 'aria-label': 'Close', textContent: '✕' }));
}

function buildCard(ac) {
    card = {
        icao: ac.icao, name: h('h1'), operator: h('div', { className: 'sub' }), type: h('div', { className: 'sub' }),
        warning: h('div', { className: 'warning' }), source: h('div', { className: 'source' }), profile: h('div', { className: 'profile' }),
        star: h('button', { className: 'star', title: 'Star: tell me when it is back' }),
        sourceText: h('span'),
        fields: {
            altitude: field('Altitude'), climb: field('Vertical speed'), speed: field('Speed'),
            heading: field('Heading'), distance: field('Distance'), look: field('Where to look'),
            registration: field('Registration'), icao: field('ICAO address'),
            squawk: field('Squawk'), age: field('Last position')
        }
    };
    card.star.onclick = () => attempt(async () => {
        const on = card.star.getAttribute('aria-pressed') !== 'true';
        await api(`/api/adsb/favourites/${card.icao}?on=${on}`, {});
        if (known(card.icao)) known(card.icao).favourite = on;
        showStar(on);
    }, 'The star was not saved');
    card.source.append(card.sourceText, h('a', { href: 'https://adsb.fi', target: '_blank', rel: 'noopener' }, 'adsb.fi'), '.');
    card.follow = h('button', { onclick: () => setFollowing(!following) }, 'Follow');
    card.replay = h('button', { onclick: () => startPlayer(trails[card.icao].points, shapeOf(ac)) }, 'Replay');
    const earlier = h('button', { onclick: () => searchHistory(card.icao) }, 'Earlier');
    earlier.title = 'Earlier flights of this aircraft';
    $('card').replaceChildren(
        cardTop(card.name, () => select(null), card.star), card.operator, card.type, card.warning, card.source,
        h('dl', {}, ...Object.values(card.fields).map(each => each.element)),
        card.profile, h('div', { className: 'actions' }, card.follow, card.replay, earlier));
}

function showStar(on) {
    setText(card.star, on ? '★' : '☆');
    card.star.setAttribute('aria-pressed', on);
    card.star.setAttribute('aria-label', on ? 'Remove star' : 'Add star');
}

function updateCard() {
    const ac = known(selected);
    if (!ac) {
        // Out of range: keep the last data, but say so
        if (card.ac) setField(card.fields.age, 'Out of range');
        return;
    }
    const points = trails[ac.icao]?.points || [];
    card.ac = ac;
    card.replay.disabled = points.length < 2;
    card.follow.disabled = !planes[ac.icao];
    setText(card.name, title(ac));
    setText(card.operator, ac.operator);
    setText(card.type, ac.type_name || ac.type);
    card.warning.hidden = !ac.emergency;
    setText(card.warning, ac.emergency);
    card.source.hidden = !ac.network;
    setText(card.sourceText, latest[ac.icao] ? 'You hear this aircraft, but without a recent position. This is from '
        : 'You do not hear this aircraft. This is from ');
    showStar(ac.favourite);

    const f = card.fields;
    setField(f.altitude, altitudeText(ac), ac.altitude != null && !ac.on_ground ? `${number(ac.altitude * 0.3048)} m` : '');
    setField(f.climb, ac.vertical_rate == null ? null : climbText(ac) ? `${number(Math.abs(ac.vertical_rate))} ft/min${climbText(ac)}` : 'Level');
    setField(f.speed, ac.speed == null ? null : `${ac.speed} kt`, ac.speed == null ? '' : `${number(ac.speed * 1.852)} km/h`);
    setField(f.heading, ac.heading == null ? null : `${ac.heading}° ${compass(ac.heading)}`);
    if (ac.from) {
        setField(f.distance, kilometers(ac.from.km));
        // Angle above the horizon, allowing for the curve of the earth
        const height = (ac.altitude || 0) * 0.0003048 - ac.from.km ** 2 / 12742;
        const angle = Math.round(Math.atan2(height, ac.from.km) / RAD);
        setField(f.look, `${compass(ac.from.bearing)} (${Math.round(ac.from.bearing)}°)`,
            ac.on_ground ? '' : angle > 0 ? `${angle}° above the horizon` : 'Near the horizon');
    } else {
        setField(f.distance, null, receiver ? 'No position yet' : 'Set your antenna position');
        setField(f.look, null);
    }
    setField(f.registration, ac.registration);
    setField(f.icao, ac.icao);
    setField(f.squawk, ac.squawk);
    setField(f.age, !hasPosition(ac) ? 'None yet' : ac.position_age == null ? '–'
        : ac.position_age < 2 ? 'Just now' : `${number(ac.position_age)} s ago`);

    if (card.profilePoints !== points.length) {
        card.profilePoints = points.length;
        card.profile.replaceChildren(...altitudeProfile(points));
    }
}

/** Small chart of altitude over time. */
function altitudeProfile(points) {
    const known = points.filter(point => point[3] != null);
    if (known.length < 3) return [];
    const [width, height] = [270, 44];
    const start = known[0][0], duration = known.at(-1)[0] - start || 1;
    const top = Math.max(...known.map(point => point[3]), 1000);
    const line = known.map(point => `${((point[0] - start) / duration * width).toFixed(1)},${(height - point[3] / top * height).toFixed(1)}`);
    const chart = svg('svg', { class: 'chart', viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-label': 'Altitude over time' },
        svg('polygon', { points: `0,${height} ${line.join(' ')} ${width},${height}`, fill: '#338ced', opacity: 0.12 }),
        svg('polyline', { points: line.join(' '), fill: 'none', stroke: '#338ced', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
    chart.addEventListener('pointermove', event => {
        const box = chart.getBoundingClientRect();
        const time = start + (event.clientX - box.left) / box.width * duration;
        const near = known.reduce((best, point) => Math.abs(point[0] - time) < Math.abs(best[0] - time) ? point : best);
        showTip(event, `${number(near[3])} ft`, clock(near[0]));
    });
    chart.addEventListener('pointerleave', hideTip);
    return [h('div', { className: 'fine' }, `Altitude since ${clock(start)}, highest ${number(top)} ft`), chart];
}

// --- Replay of a track -----------------------------------------------------

const SPEEDS = [10, 30, 60, 120];
let player = null;
let playerSpeed = 30;

function startPlayer(points, shape) {
    stopPlayer();
    setFollowing(false);
    const icon = createIcon(shape);
    icon.path.setAttribute('fill', '#fff');
    player = {
        points: [...points], start: points[0][0], end: points.at(-1)[0], time: points[0][0],
        playing: true, last: now(), ...icon, marker: addMarker(icon, [points[0][1], points[0][2]])
    };
    $('player').hidden = false;
    map.fitBounds(L.latLngBounds(points.map(point => [point[1], point[2]])).pad(0.15), { maxZoom: 11 });
}

function stopPlayer() {
    player?.marker.remove();
    player = null;
    $('player').hidden = true;
}

function animatePlayer(time) {
    if (!player) return;
    if (player.playing) player.time += (time - player.last) * playerSpeed;
    player.last = time;
    if (player.time >= player.end) {
        player.time = player.end;
        player.playing = false;
    }
    const next = Math.max(1, player.points.findIndex(point => point[0] >= player.time));
    const [from, to] = [player.points[next - 1], player.points[next]];
    const part = Math.min(Math.max((player.time - from[0]) / (to[0] - from[0] || 1), 0), 1);
    const between = index => from[index] + (to[index] - from[index]) * part;
    player.marker.setLatLng([between(1), between(2)]);
    player.svg.style.transform = `rotate(${to[5] ?? distanceAndBearing(from.slice(1, 3), to.slice(1, 3)).bearing}deg)`;
    player.path.setAttribute('fill', altitudeColor(to[3]));
    setText($('player-time'), new Date(player.time * 1000).toLocaleTimeString('en-GB'));
    setText($('player-toggle'), player.playing ? '❚❚' : '▶');
    $('player-toggle').setAttribute('aria-label', player.playing ? 'Pause' : 'Play');
    $('player-position').value = (player.time - player.start) / (player.end - player.start || 1) * 1000;
}

// --- Range per direction ---------------------------------------------------

const RANGE_COLORS = ['#338ced', '#e76624'];
let setups = [];
let shownSetups = [];               // ids, at most two, in the order of RANGE_COLORS

async function loadRange() {
    setups = await api('/api/adsb/setups');
    shownSetups = shownSetups.filter(id => setups.some(setup => setup.id === id));
    if (!shownSetups.length && setups.length) shownSetups = [setups[0].id];
    showRange();
}

function showRange() {
    const content = $('range-content');
    const visible = currentView === 'range';
    rangeLayer.clearLayers();
    if (!visible) return;
    if (!receiver) {
        content.replaceChildren(
            h('p', {}, 'To measure how far you receive in each direction, the page needs to know where your antenna is.'),
            h('button', { className: 'primary', onclick: startPlacing }, 'Set antenna position…'));
        return;
    }
    content.replaceChildren(
        h('p', {}, 'The colored area shows the farthest aircraft received in each direction.'),
        h('p', { className: 'fine' }, 'Changing the antenna or its place? Start a new setup first, and compare the two after '
            + 'at least a day each. Traffic differs per hour, so short periods say little.'),
        h('button', { onclick: newSetup }, 'Start a new setup…'),
        ...setups.map(setupBlock));
    shownSetups.forEach((id, index) => drawRange(setups.find(setup => setup.id === id), RANGE_COLORS[index]));
}

function setupBlock(setup, index) {
    const place = shownSetups.indexOf(setup.id);
    const box = h('input', { type: 'checkbox', checked: place >= 0, 'aria-label': `Show ${setup.name} on the map` });
    box.onchange = () => {
        shownSetups = box.checked ? [...shownSetups, setup.id].slice(-2) : shownSetups.filter(id => id !== setup.id);
        showRange();
    };
    const swatch = h('span', { className: 'swatch' });
    swatch.style.background = RANGE_COLORS[place] || 'transparent';
    const figures = [
        ['Typical range', setup.median_km == null ? '–' : kilometers(setup.median_km)],
        ['Farthest', setup.max_km == null ? '–' : kilometers(setup.max_km)],
        ['Messages', setup.messages_per_second == null ? '–' : `${setup.messages_per_second}/s`]
    ];
    return h('div', { className: 'setup' },
        h('div', { className: 'title' }, box, swatch, h('strong', {}, setup.name),
            h('button', { onclick: () => renameSetup(setup) }, 'Rename')),
        h('div', { className: 'fine' }, `${index ? 'From' : 'Since'} ${shortDay(setup.started_at)} ${clock(setup.started_at)}, `
            + `${setup.hours} h received, ${setup.sectors.length} of 72 directions`),
        h('dl', {}, ...figures.map(([name, value]) => h('div', {}, h('dt', {}, name), h('dd', {}, value)))));
}

function drawRange(setup, color) {
    if (!setup?.sectors.length) return;
    const byBearing = Object.fromEntries(setup.sectors.map(sector => [sector.bearing, sector]));
    const outline = [];
    for (let bearing = 0; bearing < 360; bearing += 5) {
        const km = byBearing[bearing]?.distance_km || 0;
        outline.push(destination(receiver, km, bearing), destination(receiver, km, bearing + 5));
    }
    L.polygon(outline, { color, weight: 2, fillOpacity: shownSetups.length > 1 ? 0.06 : 0.12 })
        .on('mousemove', event => {
            const { bearing } = distanceAndBearing(receiver, [event.latlng.lat, event.latlng.lng]);
            const sector = byBearing[Math.floor(bearing / 5) * 5];
            if (!sector) return hideTip();
            const altitude = sector.altitude == null ? '' : ` at ${number(sector.altitude)} ft`;
            showTip(event.originalEvent, `${kilometers(sector.distance_km)} ${compass(sector.bearing + 2.5)}`,
                `${setup.name}, ${sector.icao}${altitude}`);
        })
        .on('mouseout', hideTip)
        .addTo(rangeLayer);
}

async function newSetup() {
    const name = prompt('Name of the new setup, for example "Window open" or "Other antenna":')?.trim();
    if (!name) return;
    await attempt(async () => {
        const { id } = await api('/api/adsb/setups', { name: name.slice(0, 100) });
        shownSetups = [id, ...shownSetups].slice(0, 2);
        await loadRange();
    }, 'The setup was not started');
}

async function renameSetup(setup) {
    const name = prompt('New name:', setup.name)?.trim();
    if (!name) return;
    await attempt(async () => {
        await api(`/api/adsb/setups/${setup.id}`, { name: name.slice(0, 100) });
        await loadRange();
    }, 'The name was not saved');
}

// --- Antenna position ------------------------------------------------------

let placing = null;                 // the marker being placed

function startPlacing() {
    select(null);
    const position = receiver || [map.getCenter().lat, map.getCenter().lng];
    placing?.remove();
    placing = L.marker(position, { draggable: true, icon: L.divIcon({ className: 'antenna', iconSize: [22, 22] }) }).addTo(map);
    placing.on('drag', () => movePlaceMarker(placing.getLatLng()));
    if (receiver) map.setView(receiver, Math.max(map.getZoom(), 12));
    movePlaceMarker(placing.getLatLng());
    $('place').hidden = false;
    $('map').classList.add('placing');
}

function movePlaceMarker(position) {
    placing.setLatLng(position);
    $('place-lat').value = position.lat.toFixed(5);
    $('place-lon').value = position.lng.toFixed(5);
}

function stopPlacing() {
    placing?.remove();
    placing = null;
    $('place').hidden = true;
    $('map').classList.remove('placing');
}

async function savePlace(event) {
    event.preventDefault();
    const [lat, lon] = [$('place-lat').valueAsNumber, $('place-lon').valueAsNumber];
    await attempt(async () => {
        await api('/api/adsb/receiver', { lat, lon });
        receiver = [lat, lon];
        stopPlacing();
        drawRings();
        map.setView(receiver, 8);
        await loadRange();
    }, 'The position was not saved');
}

// --- History ---------------------------------------------------------------

let historyRequest = 0;
let lastFlight = null;              // the oldest flight in the list
let lastDay = null;

async function loadHistory(more = false) {
    const request = ++historyRequest;
    const query = new URLSearchParams({ search: $('history-search').value, limit: 50 });
    if (more) query.set('before', lastFlight.id);
    const flights = await attempt(() => api(`/api/adsb/flights?${query}`), 'The history could not be loaded');
    if (!flights || request !== historyRequest) return;
    const list = $('history-list');
    if (!more) {
        list.replaceChildren();
        lastDay = null;
    }
    flights.forEach(flight => {
        if (day(flight.start) !== lastDay) {
            lastDay = day(flight.start);
            list.append(h('div', { className: 'day' }, lastDay));
        }
        list.append(h('button', { className: 'row flight', onclick: () => showFlight(flight.id) },
            h('span', { className: 'name' }, title(flight), h('small', {}, flight.type || '')),
            h('span', { className: 'right' }, `${clock(flight.start)}–${clock(flight.end)}`),
            h('span', { className: 'line2' }, subtitle(flight)),
            h('span', { className: 'right line2' }, flight.max_altitude == null ? '' : `${number(flight.max_altitude)} ft`)));
    });
    if (!list.children.length) {
        list.append(h('p', { className: 'empty' }, $('history-search').value
            ? 'No flights found.' : 'Flights appear here about half a minute after they are received.'));
    }
    lastFlight = flights.at(-1) || lastFlight;
    $('history-more').hidden = flights.length < 50;
}

function searchHistory(text) {
    $('history-search').value = text;
    showView('history');
}

async function showFlight(id) {
    const flight = await attempt(() => api(`/api/adsb/flights/${id}`), 'The flight could not be loaded');
    if (!flight) return;
    select(null);
    pastFlight = flight;
    flightLayer.clearLayers();
    Object.keys(trails).forEach(drawTrail);
    const track = flight.track;
    drawTrack(track, flightLayer, { weight: 3, opacity: 0.95 });
    if (track.length) {
        map.fitBounds(L.latLngBounds(track.map(point => [point[1], point[2]])).pad(0.2), { maxZoom: 11 });
    }

    const fields = {
        time: field('Received', true), altitude: field('Highest'), speed: field('Fastest'),
        distance: field('Distance flown'), seen: field('Times seen'),
        registration: field('Registration'), icao: field('ICAO address')
    };
    setField(fields.time, `${clock(flight.start)}–${clock(flight.end)}`, day(flight.start));
    setField(fields.altitude, flight.max_altitude == null ? null : `${number(flight.max_altitude)} ft`);
    setField(fields.speed, flight.max_speed == null ? null : `${flight.max_speed} kt`);
    setField(fields.distance, flight.points ? `${number(flight.distance_km)} km` : null);
    setField(fields.seen, flight.times_seen);
    setField(fields.registration, flight.registration);
    setField(fields.icao, flight.icao);
    card = null;
    $('card').replaceChildren(
        cardTop(h('h1', {}, title(flight)), () => select(null)),
        h('div', { className: 'sub' }, flight.operator || ''),
        h('div', { className: 'sub' }, flight.type_name || flight.type || ''),
        h('dl', {}, ...Object.values(fields).map(each => each.element)),
        h('div', { className: 'profile' }, ...altitudeProfile(track)),
        h('div', { className: 'actions' }, h('button', {
            disabled: track.length < 2, onclick: () => startPlayer(track, 'jet')
        }, 'Replay')));
    $('card').hidden = false;
}

// --- Statistics ------------------------------------------------------------

const PERIODS = {
    day: { seconds: 86400, bucket: 3600, each: 'hour' },
    week: { seconds: 6 * 86400, bucket: 86400, each: 'day' },
    month: { seconds: 29 * 86400, bucket: 86400, each: 'day' }
};
let period = 'day';

async function loadStatistics() {
    const wanted = period;
    document.querySelectorAll('#periods button').forEach(button =>
        button.setAttribute('aria-pressed', button.dataset.period === period));
    const { seconds, bucket, each } = PERIODS[period];
    const query = new URLSearchParams({
        since: Date.now() / 1000 - seconds, bucket, offset: -new Date().getTimezoneOffset() * 60
    });
    const stats = await attempt(() => api(`/api/adsb/statistics?${query}`), 'The statistics could not be loaded');
    if (!stats || wanted !== period) return;

    const label = time => each === 'hour' ? clock(time) : shortDay(time);
    const tile = (name, value, note = '') => h('div', { className: 'tile' },
        h('div', { className: 'label' }, name), h('div', { className: 'value' }, value), h('div', { className: 'note' }, note));
    const farthest = stats.farthest;
    const columns = [
        { name: `Aircraft per ${each}`, key: 'aircraft', format: number },
        { name: `Messages per ${each}`, key: 'messages', format: compact },
        ...(farthest ? [{ name: `Farthest aircraft per ${each}`, key: 'max_km', format: value => `${number(value)} km` }] : [])
    ];
    $('statistics-content').replaceChildren(
        h('div', { className: 'tiles' },
            tile('Aircraft', number(stats.aircraft), `${number(stats.total_aircraft)} since the start`),
            tile('Flights', number(stats.flights)),
            tile('Messages', compact(stats.messages)),
            tile('Farthest', farthest ? kilometers(farthest.km) : '–',
                farthest ? `${compass(farthest.bearing + 2.5)}, ${shortDay(farthest.hour)}` : 'Needs your antenna position')),
        ...columns.flatMap(column => [h('h2', {}, column.name), barChart(stats.buckets, column, label)]),
        ...ranking('Airlines and owners', stats.operators),
        ...ranking('Aircraft types', stats.types),
        h('details', {}, h('summary', {}, 'Show as table'), h('table', {},
            h('tr', {}, h('th', {}, each === 'hour' ? 'Hour' : 'Day'), ...columns.map(column =>
                h('th', {}, { aircraft: 'Aircraft', messages: 'Messages', max_km: 'Farthest' }[column.key]))),
            ...stats.buckets.toReversed().map(entry => h('tr', {}, h('td', {}, label(entry.start)),
                ...columns.map(column => h('td', {}, entry[column.key] == null ? '–' : column.format(entry[column.key]))))))));
}

function barChart(buckets, { name, key, format }, label) {
    const [width, height, left, bottom] = [320, 110, 42, 18];
    const highest = Math.max(...buckets.map(entry => entry[key] || 0), 1);
    const magnitude = 10 ** Math.floor(Math.log10(highest));
    const step = [0.5, 1, 2, 5].map(factor => factor * magnitude).find(size => highest / size <= 3 && size >= 1) || 1;
    const top = Math.ceil(highest / step) * step;
    const y = value => height - value / top * height;
    const slot = (width - left) / buckets.length;
    const chart = svg('svg', { class: 'chart', viewBox: `0 -8 ${width} ${height + bottom + 8}`, role: 'group', 'aria-label': name });
    for (let value = 0; value <= top; value += step) {
        const text = svg('text', { x: left - 6, y: y(value) + 4, 'text-anchor': 'end' });
        text.textContent = compact(value);
        chart.append(svg('line', { class: 'grid', x1: left, x2: width, y1: y(value), y2: y(value) }), text);
    }
    const labelEvery = Math.ceil(buckets.length / 6);
    buckets.forEach((entry, index) => {
        const value = entry[key] || 0;
        const x = left + index * slot;
        const bar = Math.min(slot - 2, 24);
        const size = value / top * height;
        const round = Math.min(size, bar / 2, 4);
        const group = svg('g', { class: 'hit', tabindex: 0, role: 'img', 'aria-label': `${label(entry.start)}: ${format(value)}` },
            svg('rect', { x, y: 0, width: slot, height, fill: 'transparent' }));
        if (value) {
            group.append(svg('path', {
                class: 'bar',
                d: `M${x + (slot - bar) / 2},${height}v${round - size}q0,${-round} ${round},${-round}`
                    + `h${bar - 2 * round}q${round},0 ${round},${round}v${size - round}z`
            }));
        }
        const show = event => showTip(event, format(value), label(entry.start));
        group.addEventListener('pointermove', show);
        group.addEventListener('focus', () => showTip(group, format(value), label(entry.start)));
        group.addEventListener('pointerleave', hideTip);
        group.addEventListener('blur', hideTip);
        chart.append(group);
        if (index % labelEvery === 0) {
            const text = svg('text', { x: x + slot / 2, y: height + 14, 'text-anchor': index ? 'middle' : 'start' });
            text.textContent = label(entry.start);
            chart.append(text);
        }
    });
    return chart;
}

function ranking(name, entries) {
    if (!entries.length) return [];
    return [h('h2', {}, `${name}, by number of aircraft`), ...entries.map(entry => {
        const bar = h('i');
        bar.style.width = `${entry.aircraft / entries[0].aircraft * 100}%`;
        const label = h('span', { title: entry.name }, entry.name);
        return h('div', { className: 'hbar' }, label, h('span', {}, entry.aircraft), bar);
    })];
}

/** Show a tooltip at the pointer, or above an element that has focus. */
function showTip(target, value, note) {
    const tip = $('tip');
    let { clientX: x, clientY: y } = target;
    if (x === undefined) {
        const box = target.getBoundingClientRect();
        [x, y] = [box.left + box.width / 2, box.top];
    }
    tip.replaceChildren(h('strong', {}, value), note);
    tip.hidden = false;
    tip.style.left = `${Math.min(x + 12, innerWidth - tip.offsetWidth - 6)}px`;
    tip.style.top = `${Math.max(y - tip.offsetHeight - 10, 4)}px`;
}

function hideTip() {
    $('tip').hidden = true;
}

// --- Alerts ----------------------------------------------------------------

const ALERT_NAMES = { emergency: 'Emergency', favourite: 'Starred aircraft', military: 'Military aircraft', nearby: 'Close to you' };
let unread = 0;
let checkingAlerts = false;
let audio = null;

async function checkAlerts(newest) {
    if (checkingAlerts) return;
    checkingAlerts = true;
    try {
        const since = settings.seenAlert;
        const alerts = await api('/api/adsb/alerts');
        settings.seenAlert = newest;
        saveSettings();
        // On the first visit ever, old alerts are not news
        const fresh = since === null ? [] : alerts.filter(alert => alert.time > since);
        // After being away, only count them
        const recent = fresh.filter(alert => Date.now() / 1000 - alert.time < 60);
        recent.slice(0, 3).reverse().forEach(alert => toast(
            `${ALERT_NAMES[alert.kind]}: ${alert.callsign || alert.icao}`, alert.detail,
            alert.kind === 'emergency', () => { if (latest[alert.icao]) select(alert.icao); }));
        if (recent.length && settings.sound) beep();
        if (currentView === 'alerts') showAlerts(alerts);
        else unread += fresh.length;
        showUnread();
    } catch (error) {
        console.error(error);
    } finally {
        setTimeout(() => { checkingAlerts = false; }, 5000);
    }
}

function showUnread() {
    $('alerts-count').hidden = !unread;
    setText($('alerts-count'), unread > 99 ? '99+' : unread);
}

function showAlerts(alerts) {
    $('alerts-list').replaceChildren(...alerts.map(alert => h('button', {
        className: 'row',
        onclick: () => latest[alert.icao] ? select(alert.icao) : searchHistory(alert.icao)
    },
    h('span', { className: 'name' }, alert.callsign || alert.icao,
        h('span', { className: `badge ${alert.kind === 'emergency' ? 'critical' : ''}` }, ALERT_NAMES[alert.kind])),
    h('span', { className: 'right' }, clock(alert.time)),
    h('span', { className: 'line2' }, alert.detail),
    h('span', { className: 'right line2' }, shortDay(alert.time)))));
    if (!alerts.length) $('alerts-list').append(h('p', { className: 'muted' }, 'Nothing yet.'));
}

async function saveAlertSettings() {
    const form = $('alert-settings');
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(['emergency', 'favourite', 'military', 'nearby'].map(name => [name, form[name].checked]));
    values.nearby_km = form.nearby_km.valueAsNumber;
    values.nearby_ft = Math.round(form.nearby_ft.valueAsNumber);
    await attempt(() => api('/api/adsb/alerts/settings', values), 'The alert settings were not saved');
}

function toast(heading, text, critical = false, action = null) {
    const element = h('button', { className: `toast ${critical ? 'critical' : ''}` }, h('strong', {}, heading), text);
    element.onclick = () => {
        element.remove();
        action?.();
    };
    $('toasts').append(element);
    setTimeout(() => element.remove(), 12000);
}

function beep() {
    audio ??= new AudioContext();
    audio.resume();
    [660, 880].forEach((frequency, index) => {
        const tone = audio.createOscillator(), volume = audio.createGain();
        const start = audio.currentTime + index * 0.18;
        tone.frequency.value = frequency;
        volume.gain.setValueAtTime(0.15, start);
        volume.gain.exponentialRampToValueAtTime(0.001, start + 0.3);
        tone.connect(volume).connect(audio.destination);
        tone.start(start);
        tone.stop(start + 0.3);
    });
}

// --- Views and menu --------------------------------------------------------

function showView(name) {
    currentView = name;
    document.querySelectorAll('.view').forEach(view => { view.hidden = view.id !== `view-${name}`; });
    document.querySelectorAll('#tabs button').forEach(tab => tab.setAttribute('aria-selected', tab.dataset.view === name));
    $('menu-button').setAttribute('aria-expanded', name === 'menu');
    $('alerts-button').setAttribute('aria-expanded', name === 'alerts');
    refreshView();
    showRange();
}

function refreshView() {
    if (currentView === 'aircraft') updateList();
    if (currentView === 'range') attempt(loadRange, 'The range could not be loaded');
    if (currentView === 'history') loadHistory();
    if (currentView === 'statistics') loadStatistics();
    if (currentView === 'alerts') {
        unread = 0;
        showUnread();
        attempt(async () => showAlerts(await api('/api/adsb/alerts')), 'The alerts could not be loaded');
    }
}

function showRegistry(registry) {
    setText($('registry-status'), registry.updated_at
        ? `Type, registration and owner of ${number(registry.aircraft)} aircraft, downloaded ${shortDay(registry.updated_at)}.`
        : 'Download a list (about 9 MB) to see type, registration and airline. Lookups then stay on the receiver computer.');
    const { text, source, license } = registry.attribution;
    const link = (name, url) => h('a', { href: url, target: '_blank', rel: 'noopener' }, name);
    $('registry-attribution').replaceChildren(text, ' ', link('Database', source), ' · ', link('License', license));
}

async function updateRegistry() {
    const button = $('registry-update');
    button.disabled = true;
    setText(button, 'Downloading…');
    const registry = await attempt(() => api('/api/adsb/registry/update', {}), 'The list could not be downloaded');
    if (registry?.attribution) showRegistry(registry);
    button.disabled = false;
    setText(button, 'Download latest');
}

const modeEndpoints = { gateway: '/api/decoder/start/adsb', serial: '/api/mode/serial', replay: '/api/mode/replay' };

async function setMode(wanted) {
    const inputs = document.querySelectorAll('[name=mode]');
    inputs.forEach(input => { input.disabled = true; });
    await attempt(async () => {
        await api(modeEndpoints[wanted], {});
        if (wanted !== 'gateway') return;
        await new Promise(resolve => setTimeout(resolve, 2000));
        const status = await api('/api/mode');
        if (status.active_decoder === 'adsb' && !status.decoder_status?.active) {
            toast('No data from the HackRF', 'Check that the gateway is running and the HackRF is connected.', true);
        }
    }, 'The source was not changed');
    inputs.forEach(input => { input.disabled = false; });
}

async function downloadLog() {
    const result = await attempt(() => api('/api/replay/download_log', {}), 'The log was not fetched');
    if (result) toast(result.status === 'ok' ? 'Log fetched' : 'The log was not fetched', result.message, result.status !== 'ok');
}

function bindControls() {
    document.querySelectorAll('#tabs button').forEach(tab => { tab.onclick = () => showView(tab.dataset.view); });
    const toggle = name => () => showView(currentView === name ? 'aircraft' : name);
    $('menu-button').onclick = toggle('menu');
    $('alerts-button').onclick = toggle('alerts');

    $('filter').oninput = updateList;
    $('sort').onchange = () => {
        settings.sort = $('sort').value;
        saveSettings();
        sortList();
    };
    let typing;
    $('history-search').oninput = () => {
        clearTimeout(typing);
        typing = setTimeout(loadHistory, 300);
    };
    $('history-more').onclick = () => loadHistory(true);
    document.querySelectorAll('#periods button').forEach(button => {
        button.onclick = () => {
            period = button.dataset.period;
            loadStatistics();
        };
    });

    document.querySelectorAll('[data-setting]').forEach(input => {
        input.onchange = () => {
            settings[input.dataset.setting] = input.type === 'checkbox' ? input.checked : input.value;
            saveSettings();
            applySettings();
            if (input.dataset.setting === 'network') loadNetwork();
        };
    });
    document.querySelectorAll('[name=mode]').forEach(input => { input.onchange = () => setMode(input.value); });
    $('alert-settings').onchange = event => {
        if (event.target.id !== 'alert-sound') return saveAlertSettings();
        settings.sound = event.target.checked;
        saveSettings();
        if (settings.sound) beep();
    };
    $('alert-settings').onsubmit = event => event.preventDefault();
    $('download-log').onclick = downloadLog;
    $('clear').onclick = () => attempt(() => api('/api/clear', {}), 'The list was not cleared');
    $('registry-update').onclick = updateRegistry;

    $('place-button').onclick = startPlacing;
    $('place-cancel').onclick = stopPlacing;
    $('place').onsubmit = savePlace;
    ['place-lat', 'place-lon'].forEach(id => {
        $(id).onchange = () => {
            if ($('place').checkValidity()) placing.setLatLng([$('place-lat').valueAsNumber, $('place-lon').valueAsNumber]);
        };
    });

    $('player-toggle').onclick = () => {
        if (player.time >= player.end) player.time = player.start;
        player.playing = !player.playing;
    };
    $('player-position').oninput = () => {
        player.time = player.start + $('player-position').value / 1000 * (player.end - player.start);
    };
    $('player-speed').onclick = () => {
        playerSpeed = SPEEDS[(SPEEDS.indexOf(playerSpeed) + 1) % SPEEDS.length];
        setText($('player-speed'), `${playerSpeed}×`);
    };
    $('player-close').onclick = stopPlayer;
    document.addEventListener('keydown', event => {
        if (event.key !== 'Escape') return;
        if (placing) stopPlacing();
        else select(null);
    });
}

async function start() {
    if (typeof L === 'undefined') {
        $('status-text').textContent = 'The map could not be loaded. Check the internet connection and reload.';
        return;
    }
    initMap();
    bindControls();
    const ticks = [0, 10000, 20000, 30000, 40000];
    $('legend-bar').style.background = `linear-gradient(90deg, ${
        Array.from({ length: 21 }, (_, i) => altitudeColor(i * 2000)).join(', ')})`;
    document.querySelectorAll('#legend-network svg').forEach((image, index) => image.append(svg('path', {
        d: SHAPES.jet, stroke: altitudeColor(36000), ...(index
            ? { fill: 'none', 'stroke-width': 2.5 } : { fill: altitudeColor(36000), 'stroke-width': 0 })
    })));
    $('legend-ticks').append(...ticks.map(feet => h('span', {}, feet ? number(feet) : '0 ft')));
    applySettings();

    await attempt(async () => {
        const config = await api('/api/adsb/config');
        receiver = config.receiver && [config.receiver.lat, config.receiver.lon];
        showRegistry(config.registry);
        Object.entries(config.alerts).forEach(([name, value]) => {
            const input = $('alert-settings')[name];
            if (input.type === 'checkbox') input.checked = value;
            else input.value = value;
        });
    }, 'The settings could not be loaded');
    if (receiver && !settings.view) map.setView(receiver, 8);
    drawRings();
    showView('aircraft');
    connect();
    requestAnimationFrame(animate);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) loadNetwork(); });
    setInterval(updateTails, 250);
    setInterval(() => {
        // These keep growing while the page is open
        if (['range', 'statistics'].includes(currentView) && !document.hidden) refreshView();
    }, 60000);
}

start();
