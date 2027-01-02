// Flown routes around an airport in 3D: Brussels Airport, or ?airport=EHAM from
// the worldwide archive. The server works out kind, runway
// and holding patterns; the browser draws every flight as a thin line of light,
// so routes that are used more become brighter.
//
// Scene: kilometres from the airport, x east, y up (stretched), z south.

import * as THREE from 'three';
import { OrbitControls } from 'three/orbit';
import { Night } from './airport-night.js';
import { Clip } from './airport-clip.js';

const $ = id => document.getElementById(id);
const number = value => Math.round(value).toLocaleString('en');
const setText = (element, text) => { if (element.textContent !== text) element.textContent = text; };

function h(tag, properties = {}, ...children) {
    const element = document.createElement(tag);
    Object.entries(properties).forEach(([name, value]) => {
        if (name.includes('-')) element.setAttribute(name, value);
        else if (name === 'style') Object.assign(element.style, value);
        else element[name] = value;
    });
    element.append(...children);
    return element;
}

const KM_PER_DEGREE = 111.195;
const FOOT = 0.0003048;                 // km
const PRESSURE_VALID = 3 * 3600;        // s a pressure is used before and after it was measured
const TAXI_DISTANCE = 5;              // km from the middle of the airport
const RADIUS = 100;                     // km, as on the server
const UNKNOWN = 'Not seen';
const BRUSSELS = 'EBBR';
const CODE = new URLSearchParams(location.search).get('airport') || BRUSSELS;
const AT_BRUSSELS = CODE === BRUSSELS;
const MAX_RUNWAYS = 33;                 // directions, with the unknown one
const PALETTE = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#9887ef', '#0aac23', '#eb6263'];
const GRAY = '#a3a8af';
let RUNWAYS = ['25R', '25L', '19', '01', '07L', '07R', UNKNOWN];
let COLORS = [...PALETTE.slice(0, 6), GRAY];
const SOURCE_COLORS = ['#338ced', '#e76624'];
const SOURCE_NAMES = ['My antenna', 'Other receivers'];
// [name, lat, lon, lowest and highest level in ft]. From the AIP Belgium, EBBR AD 2.22, April 2015;
// Nivor is given there as bearings and distances from two beacons
const HOLDING_POINTS = [
    ['Antwerpen', 51.1906, 4.4725, 8000, 14000], ['Bruno', 51.1186, 4.8419, 3000, 14000],
    ['Flora', 50.8767, 5.1344, 6000, 14000], ['Gosly', 50.4539, 4.4414, 10000, 23000],
    ['Kerky', 50.9269, 3.9926, 4000, 9000], ['Nivor', 50.694, 4.288, 3000, 9000]
];
// Place from OpenStreetMap; skeyes gives 54 m for the floor with the training room
const TOWER = { lat: 50.90771, lon: 4.50853, up: 0.055 };
const EYES_AT_HOME = 0.008;             // km above the ground
const KINDS = ['arrival', 'departure'];
const KIND_COLORS = ['#338ced', '#e76624', '#a3a8af'];
const KIND_NAMES = ['Arrival', 'Departure', 'Passing by'];
const COLORINGS = ['runway', 'height', 'source', 'kind'];     // numbers as in the shader

const DEFAULTS = {
    period: 'today', otherPeriod: 'latest', arrivals: true, departures: true, holds: true, hidden: [], color: 'runway',
    brightness: 0, ceiling: 25000, stretch: 4, shadow: true, own: false, fixes: true
};
const settings = { ...DEFAULTS, ...JSON.parse(localStorage.getItem('airport-routes') || '{}') };
const save = () => localStorage.setItem('airport-routes', JSON.stringify(settings));

// --- Scene -----------------------------------------------------------------

const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true });
renderer.setClearColor('#0d0f12');
renderer.autoClear = false;
// Degrees. From the side a very small angle from far away, so heights can be compared near and far
const FAR_FOV = 25, SIDE_FOV = 6, STANDING_FOV = 65;
const camera = new THREE.PerspectiveCamera(FAR_FOV, 1, 0.1, 3000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.maxPolarAngle = Math.PI / 2;       // never below the ground, but exactly level is fine
controls.minDistance = 4;
controls.maxDistance = 4000;
controls.enableDamping = true;
controls.dampingFactor = 0.12;

const ground = new THREE.Scene();
const tracks = new THREE.Scene();
const glow = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
const screen = new THREE.Scene();
const screenCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

// Light of all lines is added up first, and then made visible. Adding up on the
// screen itself would turn every busy route white and hide its color.
screen.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    uniforms: { light: { value: glow.texture } },
    vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `
        uniform sampler2D light; varying vec2 at;
        void main() {
            vec3 sum = texture2D(light, at).rgb;
            float most = max(sum.r, max(sum.g, sum.b));
            if (most <= 0.) discard;
            float alpha = 1. - exp(-most);
            vec3 color = mix(sum / most, vec3(1.), .65 * smoothstep(3., 25., most));
            gl_FragColor = vec4(color * alpha, alpha);
        }`,
    transparent: true, depthTest: false, depthWrite: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor
})));

function runwayColors() {
    return Array.from({ length: MAX_RUNWAYS }, (_, i) =>
        new THREE.Color().setStyle(COLORS[i] || GRAY, THREE.LinearSRGBColorSpace));
}

/** Every direction its own color, or, when there are too many, every runway. */
function nameRunways(pairs) {
    if (AT_BRUSSELS) return;
    const names = pairs.flatMap(pair => pair.names).slice(0, MAX_RUNWAYS - 1);
    const perPair = names.length > PALETTE.length;
    RUNWAYS = [...names, UNKNOWN];
    COLORS = [...names.map((_, i) => PALETTE[perPair ? Math.floor(i / 2) : i] || GRAY), GRAY];
    uniforms.colors.value = runwayColors();
}

const uniforms = {
    size: { value: new THREE.Vector2() }, stretch: { value: 1 }, now: { value: 0 }, trail: { value: 0 },
    ceiling: { value: 0 }, strength: { value: 1 }, chosen: { value: -1 }, colorBy: { value: 0 },
    kinds: { value: [1, 1, 1] }, runways: { value: Array(MAX_RUNWAYS).fill(1) },
    colors: { value: runwayColors() },
    sources: { value: SOURCE_COLORS.map(color => new THREE.Color().setStyle(color, THREE.LinearSRGBColorSpace)) },
    kindColors: { value: KIND_COLORS.map(color => new THREE.Color().setStyle(color, THREE.LinearSRGBColorSpace)) }
};

function lineMaterial(shadow) {
    return new THREE.ShaderMaterial({
        uniforms: { ...uniforms, shadow: { value: shadow ? 1 : 0 } },
        vertexShader: `
            uniform vec2 size; uniform float stretch, now, trail, ceiling, strength, chosen, shadow;
            uniform int colorBy; uniform float kinds[3], runways[${MAX_RUNWAYS}];
            uniform vec3 colors[${MAX_RUNWAYS}], sources[2], kindColors[3];
            attribute vec3 from, to; attribute vec2 times; attribute vec4 kind; attribute float flight;
            varying vec3 light; varying float side, wide;

            vec3 byHeight(float km) {
                float feet = clamp(km / ${FOOT}, 0., 25000.);
                float hue = (feet < 10000. ? 25. + feet / 10000. * 115. : 140. + (feet - 10000.) / 15000. * 160.) / 60.;
                return clamp(abs(mod(hue + vec3(0., 4., 2.), 6.) - 3.) - 1., 0., 1.) * .8 + .2;
            }
            void main() {
                int runway = int(kind.x + .5), type = int(kind.y + .5);
                bool hold = kind.w > .5;
                bool shown = (type < 2 && kinds[type] > .5 && runways[runway] > .5) || (hold && kinds[2] > .5);
                gl_Position = vec4(2., 2., 2., 1.);
                if (!shown || times.x >= now || min(from.y, to.y) > ceiling) return;

                // The flight that is under way ends at this moment
                float part = times.y > now ? (now - times.x) / (times.y - times.x) : 1.;
                vec3 end = mix(from, to, part);
                float up = shadow > .5 ? 0. : stretch;
                vec4 a = projectionMatrix * viewMatrix * vec4(from.x, from.y * up, from.z, 1.);
                vec4 b = projectionMatrix * viewMatrix * vec4(end.x, end.y * up, end.z, 1.);
                const float near = .05;
                if (a.w < near && b.w < near) return;
                if (a.w < near) a = mix(a, b, (near - a.w) / (b.w - a.w));
                if (b.w < near) b = mix(b, a, (near - b.w) / (a.w - b.w));

                vec2 along = (b.xy / b.w - a.xy / a.w) * size;
                along = length(along) > .0001 ? normalize(along) : vec2(1., 0.);
                bool picked = abs(flight - chosen) < .5;
                float fresh = trail > 0. ? exp((times.y - now) / trail) : 0.;
                wide = (picked ? 2.2 : hold ? 1.5 : .9) + fresh;
                vec4 place = position.x < .5 ? a : b;
                place.xy += vec2(-along.y, along.x) * position.y * (wide + 1.) / size * 2. * place.w;
                gl_Position = place;
                side = position.y * (wide + 1.);

                vec3 color = colorBy == 1 ? byHeight(mix(from.y, end.y, position.x))
                    : colorBy == 2 ? sources[int(kind.z + .5)]
                    : colorBy == 3 ? kindColors[type] : colors[runway];
                float power = strength * (hold ? 1.8 : 1.) + fresh * .9;
                if (chosen >= 0.) power = picked ? 3. : power * .25;
                light = color * power * (shadow > .5 ? .22 : 1.);
            }`,
        fragmentShader: `
            varying vec3 light; varying float side, wide;
            void main() { gl_FragColor = vec4(light * clamp(wide + .5 - abs(side), 0., 1.), 1.); }`,
        transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
        blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor
    });
}

const shadowLines = new THREE.Mesh(new THREE.InstancedBufferGeometry(), lineMaterial(true));
const lines = new THREE.Mesh(shadowLines.geometry, lineMaterial(false));
[shadowLines, lines].forEach(mesh => {
    mesh.frustumCulled = false;
    tracks.add(mesh);
});

// --- Data ------------------------------------------------------------------

let airport = null;                 // [lat, lon]
let airportName = '';
let airportHeight = 0;              // ft above sea level
let newestDay = null;               // of the worldwide archive, as 2026-12-30
let flights = [];                   // without points, in the order of their number
let segments = null;                // arrays as given to the graphics card
let start = 0, end = 1;             // unix time of the first and last point
let request = 0;

const midnight = (date, days = 0) => new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
const isoDay = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;

const currentPeriod = () => AT_BRUSSELS ? settings.period : settings.otherPeriod;

function chosenPeriod() {
    const today = midnight(new Date());
    const monday = midnight(today, -((today.getDay() + 6) % 7));
    const custom = id => { const [y, m, d] = $(id).value.split('-').map(Number); return new Date(y, m - 1, d); };
    if (currentPeriod() === 'latest') {
        const start = Date.parse(`${newestDay}T00:00:00Z`) / 1000;      // the archive has days in UTC
        return [start, start + 86400];
    }
    const [first, after] = {
        today: () => [today, midnight(today, 1)],
        yesterday: () => [midnight(today, -1), today],
        week: () => [midnight(today, -7), midnight(today, 1)],
        lastweek: () => [midnight(monday, -7), monday],
        custom: () => [custom('from'), midnight(custom('to'), 1)]
    }[currentPeriod()]();
    return [first.getTime() / 1000, after.getTime() / 1000];
}

/** Feet to add to an altitude for standard pressure, or null when the pressure is not known. */
function pressureCorrection(pressure) {
    let i = 0;
    const feet = qnh => -145366.45 * (1 - (qnh / 1013.25) ** 0.190284);
    return time => {
        if (!pressure.length) return null;
        while (i > 0 && pressure[i][0] > time) i--;
        while (i < pressure.length - 1 && pressure[i + 1][0] <= time) i++;
        const [before, after] = [pressure[i], pressure[i + 1]];
        if (time < before[0]) return before[0] - time < PRESSURE_VALID ? feet(before[1]) : null;
        if (after && after[0] - before[0] < 2 * PRESSURE_VALID) {
            return feet(before[1] + (after[1] - before[1]) * (time - before[0]) / (after[0] - before[0]));
        }
        if (time - before[0] < PRESSURE_VALID) return feet(before[1]);
        return after && after[0] - time < PRESSURE_VALID ? feet(after[1]) : null;
    };
}

async function load(keepTime = false) {
    clearTimeout(load.again);
    // Not under way: everything would jump
    if (keepTime && (playing || night.busy || clip.active)) return load.again = setTimeout(() => load(true), 4000);
    const mine = ++request;
    const [since, until] = chosenPeriod();
    if (!(until > since)) return setText($('summary'), 'The last day is before the first.');
    if (!keepTime) setText($('summary'), 'Loading…');
    let data;
    try {
        const query = new URLSearchParams({ since, until, own: AT_BRUSSELS && settings.own, airport: CODE });
        const response = await fetch(`/api/adsb/routes?${query}`);
        if (response.status === 404) return setText($('summary'), 'This airport is not known.');
        if (response.status === 422) return setText($('summary'), 'Choose at most 31 days.');
        if (!response.ok) throw new Error(response.status);
        data = await response.json();
    } catch (error) {
        console.error(error);
        if (mine === request) setText($('summary'), 'The routes could not be loaded. Is the receiver computer on?');
        return;
    }
    if (mine !== request) return;
    if (keepTime && (playing || night.busy || clip.active)) return load.again = setTimeout(() => load(true), 4000);
    const wasAtEnd = moment >= end;
    if (data.pending) load.again = setTimeout(() => load(true), 4000);
    if (!airport) nameRunways(data.airport.runways);
    build(data, since, until);
    if (!keepTime || wasAtEnd) moment = end;
    showCounts(data);
    applySettings();
    if (!$('axis').options.length) {
        showAirport(data.airport);
        showRunways(data.airport.runways);
        if (AT_BRUSSELS) showHoldingPoints();
        showCompass();
        night.begin(data.airport);
        loadHome();
        chooseAxis();
        setView('angle', false);
    }
    chooseAxis();
}

function build(data, since, until) {
    airport = data.airport.place;
    airportHeight = data.airport.elevation;
    const east = KM_PER_DEGREE * Math.cos(airport[0] * Math.PI / 180);
    const correction = pressureCorrection(data.pressure);
    const most = data.flights.reduce((sum, flight) => sum + flight.points.length, 0);
    const [from, to] = [new Float32Array(most * 3), new Float32Array(most * 3)];
    const [times, kind, flight] = [new Float32Array(most * 2), new Uint8Array(most * 4), new Float32Array(most)];
    const heights = new Float32Array(most * 2);
    let count = 0;
    flights = [];
    start = Infinity;
    end = -Infinity;
    const chosen = flights[uniforms.chosen.value]?.key;

    data.flights.forEach(item => {
        const points = item.points.filter(point => point[0] >= since && point[0] < until);
        const firstKnown = points.find(point => point[3] != null);
        if (!firstKnown) return;
        const type = item.kind ? KINDS.indexOf(item.kind) : 2;
        const runway = RUNWAYS.indexOf(item.runway ?? UNKNOWN);
        const info = {
            key: `${item.icao} ${item.points[0][0]}`, icao: item.icao, name: item.callsign || item.icao, type, runway,
            holds: item.holds, corrected: false
        };
        const lastKnown = points.findLast(point => point[3] != null);
        let altitude = firstKnown[3], last = null;
        points.forEach(([time, lat, lon, feet, other]) => {
            altitude = feet ?? altitude;
            const add = correction(time);
            if (add !== null) info.corrected = true;
            const [x, z] = [(lon - airport[1]) * east, -(lat - airport[0]) * KM_PER_DEGREE];
            // No altitude is sent on the ground: before the climb and after the landing
            const taxiing = feet == null && Math.hypot(x, z) < TAXI_DISTANCE && (time < firstKnown[0] || time > lastKnown[0]);
            // Runways can be lower than the official height of the airport; the night photo has the real land
            const height = taxiing ? -1 : (altitude + (add ?? 0) - airportHeight) * FOOT;
            const place = [x, Math.max(0, height), z];
            start = Math.min(start, time);
            end = Math.max(end, time);
            const hold = item.holds.some(each => time >= each[0] && time <= each[1] + 1);
            // No line where nobody received anything
            if (last && time > last.time && time - last.time <= data.max_gap && (type < 2 || hold)) {
                from.set(last.place, count * 3);
                to.set(place, count * 3);
                heights.set([last.height, height], count * 2);
                times.set([last.time - since, time - since], count * 2);
                kind.set([runway, type, other | last.other, hold ? 1 : 0], count * 4);
                flight[count++] = flights.length;
            }
            last = { time, place, other, height };
        });
        flights.push(info);
    });
    if (!flights.length) [start, end] = [since, Math.min(until, Date.now() / 1000)];
    segments = { from, to, heights, times, kind, flight, count, since };

    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    [['from', from, 3], ['to', to, 3], ['times', times, 2], ['kind', kind, 4], ['flight', flight, 1]].forEach(
        ([name, array, size]) => geometry.setAttribute(name,
            new THREE.InstancedBufferAttribute(array.subarray(0, Math.max(count, 1) * size), size)));
    geometry.instanceCount = count;
    lines.geometry.dispose();
    lines.geometry = shadowLines.geometry = geometry;
    uniforms.chosen.value = chosen === undefined ? -1 : flights.findIndex(each => each.key === chosen);
}

/** Place in the scene, on the ground. */
function toScene(lat, lon) {
    return new THREE.Vector3((lon - airport[1]) * KM_PER_DEGREE * Math.cos(airport[0] * Math.PI / 180), 0,
        -(lat - airport[0]) * KM_PER_DEGREE);
}

// --- Map on the ground -----------------------------------------------------

const TILE_LEVELS = [9, 16];
const tiles = new Map();            // "z/x/y" -> mesh
const textures = new THREE.TextureLoader().setCrossOrigin('anonymous');

function tileBox(z, x, y) {
    const east = KM_PER_DEGREE * Math.cos(airport[0] * Math.PI / 180);
    const lon = column => (column / 2 ** z * 360 - 180 - airport[1]) * east;
    const lat = row => -(Math.atan(Math.sinh(Math.PI * (1 - 2 * row / 2 ** z))) * 180 / Math.PI - airport[0]) * KM_PER_DEGREE;
    return [lon(x), lat(y), lon(x + 1), lat(y + 1)];
}

function addTile(key, z, [west, north, east, south]) {
    const geometry = new THREE.PlaneGeometry(east - west, south - north).rotateX(-Math.PI / 2);
    const material = new THREE.ShaderMaterial({
        uniforms: { map: { value: null } },
        vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
        fragmentShader: `
            uniform sampler2D map; varying vec2 at;
            void main() {
                vec3 color = 1. - texture2D(map, at).rgb;
                float gray = dot(color, vec3(.3, .6, .1));
                gl_FragColor = vec4(mix(vec3(gray), 1. - texture2D(map, at).brg, .12) * .55 + .03, 1.);
            }`,
        depthTest: false, depthWrite: false
    });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set((west + east) / 2, 0, (north + south) / 2);
    mesh.renderOrder = z;           // detailed tiles over coarse ones
    mesh.visible = false;
    tiles.set(key, mesh);
    ground.add(mesh);
    textures.load(`https://tile.openstreetmap.org/${key}.png`, texture => {
        texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
        material.uniforms.map.value = texture;
        mesh.userData.loaded = true;
        updateTiles();
        draw();
    }, undefined, () => { mesh.userData.failed = true; });
}

/** Show, and when needed request, only the tiles that are in view; true when these are all there. */
function updateTiles() {
    if (!airport) return true;
    const wanted = new Set();
    const frustum = new THREE.Frustum().setFromProjectionMatrix(
        new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const pixels = (picture?.detail ?? innerHeight) / 2 / Math.tan(camera.fov * Math.PI / 360);
    const visit = (z, x, y) => {
        const box = tileBox(z, x, y);
        const [west, north, east, south] = box;
        if (Math.max(west, -east, north, -south) > RADIUS + 10) return;
        const volume = new THREE.Box3(new THREE.Vector3(west, 0, north), new THREE.Vector3(east, 0.001, south));
        if (!frustum.intersectsBox(volume)) return;
        const key = `${z}/${x}/${y}`;
        wanted.add(key);
        if (!tiles.has(key)) addTile(key, z, box);
        if (z < TILE_LEVELS[1] && (east - west) / Math.max(volume.distanceToPoint(camera.position), 0.1) * pixels > 420) {
            [[0, 0], [1, 0], [0, 1], [1, 1]].forEach(([dx, dy]) => visit(z + 1, 2 * x + dx, 2 * y + dy));
        }
    };
    if (ground.visible) {
        const z = TILE_LEVELS[0], size = 2 ** z;
        const column = Math.floor((airport[1] + 180) / 360 * size);
        const row = Math.floor((1 - Math.asinh(Math.tan(airport[0] * Math.PI / 180)) / Math.PI) / 2 * size);
        const [west, , east] = tileBox(z, column, row);
        const reach = Math.ceil((RADIUS + 10) / (east - west));
        for (let dx = -reach; dx <= reach; dx++) for (let dy = -reach; dy <= reach; dy++) visit(z, column + dx, row + dy);
    }
    tiles.forEach((mesh, key) => { mesh.visible = wanted.has(key) && Boolean(mesh.userData.loaded); });
    if (tiles.size > 400) {
        [...tiles].filter(([key]) => !wanted.has(key)).slice(0, 200).forEach(([key, mesh]) => {
            mesh.material.uniforms.map.value?.dispose();
            mesh.geometry.dispose();
            mesh.material.dispose();
            ground.remove(mesh);
            tiles.delete(key);
        });
    }
    return [...wanted].every(key => tiles.get(key).userData.loaded || tiles.get(key).userData.failed);
}

// --- Runways and height scale ----------------------------------------------

const overlay = new THREE.Scene();
const labels = [];                  // { element, place() -> Vector3 or null, align }
let axisChosen = false;
const runwayEnds = {};                // name -> { from, to } in km, from is where a landing starts

function addLabel(className, text, place, align = '-50%, -50%') {
    const element = h('span', { className }, text);
    $('labels').append(element);
    labels.push({ element, place, align });
    return element;
}

function showRunways(runways) {
    const place = each => toScene(...each);
    const points = [];
    runways.forEach(({ names, ends }) => {
        const [a, b] = ends.map(place);
        runwayEnds[names[0]] = { from: a, to: b };
        runwayEnds[names[1]] = { from: b, to: a };
        const beside = b.clone().sub(a).normalize().cross(new THREE.Vector3(0, 1, 0)).multiplyScalar(0.045);
        const corners = [a.clone().add(beside), a.clone().sub(beside), b.clone().sub(beside), b.clone().add(beside)];
        points.push(...[0, 1, 2, 0, 2, 3].map(i => corners[i]));
        overlay.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]),
            new THREE.LineBasicMaterial({ color: '#ffffff', depthTest: false })));
        [[names[0], a, b], [names[1], b, a]].forEach(([name, near, far]) => {
            const at = near.clone().add(near.clone().sub(far).normalize().multiplyScalar(0.5));
            addLabel('runway', name, () => (standing || reach() < 160) && at);
        });
    });
    overlay.add(new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(points),
        new THREE.MeshBasicMaterial({ color: '#ffffff', side: THREE.DoubleSide, depthTest: false })));
    $('axis').append(...Object.keys(runwayEnds).sort().map(name => h('option', {}, name)));
}

function showAirport(info) {
    airportName = info.name;
    document.title = `${info.name} routes`;
    setText(document.querySelector('h1'), `${info.name} routes`);
    document.querySelectorAll('[data-brussels]').forEach(element => { element.hidden = !AT_BRUSSELS; });
}

/** Search box for other airports, when the receiver computer has the worldwide archive. */
async function offerAirports() {
    const search = async text => (await fetch(`/api/adsb/airports?${new URLSearchParams({ search: text })}`)).json();
    newestDay = (await search('')).newest;
    $('choose-airport').hidden = !newestDay;
    document.querySelectorAll('[data-other]').forEach(option => { option.hidden = AT_BRUSSELS; });
    let timer = null, latest = 0;
    $('airport-search').oninput = () => {
        clearTimeout(timer);
        timer = setTimeout(async () => {
            const mine = ++latest, text = $('airport-search').value.trim();
            const airports = text.length < 2 ? [] : (await search(text)).airports;
            if (mine !== latest) return;
            $('airport-results').replaceChildren(...airports.map(each => h('a',
                { href: each.code === BRUSSELS ? location.pathname : `?airport=${encodeURIComponent(each.code)}` }, each.name,
                h('small', {}, [each.iata, each.code, each.city, each.country].filter(Boolean).join(' · ')))));
            if (text.length >= 2 && !airports.length) $('airport-results').append(h('small', {}, 'No airport found.'));
        }, 250);
    };
    $('airport-search').onkeydown = event => {
        if (event.key === 'Enter') $('airport-results').querySelector('a')?.click();
    };
}

/** Names of the directions on the horizon, when standing somewhere. */
function showCompass() {
    ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'].forEach((name, i) => {
        const angle = i * Math.PI / 4;
        addLabel('compass', name, () => standing && new THREE.Vector3(
            standing.at.x + 50 * Math.sin(angle), standing.up, standing.at.z - 50 * Math.cos(angle)), '-50%, 40%');
    });
}

/** The antenna position only comes from the receiver computer, and is not shown on the map. */
async function loadHome() {
    try {
        const { receiver } = await (await fetch('/api/adsb/config')).json();
        const home = receiver && toScene(receiver.lat, receiver.lon);
        $('stand-home').hidden = !home || Math.hypot(home.x, home.z) > RADIUS;
        $('stand-home').onclick = () => stand('at home', home, EYES_AT_HOME, new THREE.Vector3());
    } catch (error) {
        console.error(error);
    }
}

/** Look along the runway with the most landings, until the user chooses another one. */
function chooseAxis() {
    if (axisChosen) return;
    const landings = name => flights.filter(each => each.type === 0 && RUNWAYS[each.runway] === name).length;
    $('axis').value = Object.keys(runwayEnds).reduce((best, name) => landings(name) > landings(best) ? name : best);
}

const fixes = new THREE.Group();    // scaled to the stretched height

/** A line above each holding point, bright between the levels where aircraft wait. */
function showHoldingPoints() {
    const line = (points, opacity) => new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),
        new THREE.LineBasicMaterial({ color: '#ffd866', transparent: true, opacity, depthTest: false }));
    HOLDING_POINTS.forEach(([name, lat, lon, low, high]) => {
        const at = feet => toScene(lat, lon).setY(feet * FOOT);
        fixes.add(line([at(0), at(low)], 0.3), line([at(low), at(high)], 0.9));
        addLabel('fix', `${name} ${number(low)}–${number(high)} ft`, () => {
            const top = at(high);
            return settings.fixes && top.setY(top.y * stretch());
        }, '-50%, -110%');
    });
    overlay.add(fixes);
}

// The point everything turns around, shown while moving
const pivot = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(
    Array.from({ length: 48 }, (_, i) => new THREE.Vector3(Math.cos(i * Math.PI / 24), 0, Math.sin(i * Math.PI / 24)))),
new THREE.LineBasicMaterial({ color: '#ffffff', depthTest: false }));
overlay.add(pivot);

// Level lines through the point the camera turns around, so that heights there can be read
const SCALE_LINES = 12;
const scale = new THREE.LineSegments(
    new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(SCALE_LINES * 6), 3)),
    new THREE.LineBasicMaterial({ color: '#a3a8af', transparent: true, depthTest: false }));
scale.frustumCulled = false;
overlay.add(scale);
const scalePlaces = Array.from({ length: SCALE_LINES }, () => ({ at: new THREE.Vector3(), shown: false }));
const scaleLabels = scalePlaces.map(place => addLabel('height', '', () => place.shown && place.at, '0, -100%'));

function updateScale() {
    const level = standing ? 0 : Math.min(1, Math.max(0, (controls.getPolarAngle() * 180 / Math.PI - 60) / 15));
    scale.visible = level > 0 && !standing;
    scale.material.opacity = 0.35 * level;
    const distance = camera.position.distanceTo(controls.target);
    const halfHeight = distance * Math.tan(camera.fov * Math.PI / 360);
    const pixel = 2 * halfHeight / (picture?.height ?? innerHeight);
    const perFoot = FOOT * stretch();
    const step = [500, 1000, 2000, 5000, 10000, 20000].find(feet => feet * perFoot / pixel > 42) || 50000;
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion);
    const half = halfHeight * camera.aspect;
    // Start to the right of the settings
    const panel = !picture && innerWidth > 760 && !$('settings').hidden ? 315 * pixel : 10 * pixel;
    const positions = scale.geometry.attributes.position;
    scalePlaces.forEach((place, i) => {
        const feet = i * step;
        place.shown = level > 0.5 && feet <= 40000;
        const y = place.shown ? feet * perFoot : 0;
        place.at.set(controls.target.x, y, controls.target.z).addScaledVector(right, -half + panel);
        positions.setXYZ(2 * i, place.at.x, y, place.at.z);
        positions.setXYZ(2 * i + 1, controls.target.x + right.x * half, y, controls.target.z + right.z * half);
        setText(scaleLabels[i], `${number(feet)} ft · ${number(feet * 0.3048)} m`);
    });
    positions.needsUpdate = true;
}

/** Labels that are in the picture, with their place in pixels of the page. */
function placeLabels() {
    const { width, height } = picture ?? { width: innerWidth, height: innerHeight };
    const taken = [], placed = [];
    // The chosen runway first: names that would be on top of another one are left out
    const first = ({ element }) => Number(element.textContent === $('axis').value);
    [...labels].sort((a, b) => first(b) - first(a)).forEach(({ element, place, align }) => {
        const at = place();
        const spot = at && at.clone().project(camera);
        const left = !spot || spot.z > 1 || Math.abs(spot.x) > 1.05 || Math.abs(spot.y) > 1.05
            || taken.some(each => Math.abs(each.x - spot.x) * width < 76 && Math.abs(each.y - spot.y) * height < 36);
        if (left) return;
        taken.push(spot);
        placed.push({ element, align, x: (spot.x + 1) / 2 * width, y: (1 - spot.y) / 2 * height });
    });
    return placed;
}

function updateLabels() {
    const placed = new Set(placeLabels().map(({ element, align, x, y }) => {
        element.style.transform = `translate(${x}px, ${y}px) translate(${align})`;
        return element;
    }));
    labels.forEach(({ element }) => { element.hidden = !placed.has(element); });
}

// --- Points of view --------------------------------------------------------

let journey = null;

let takes = 0;                      // how often the camera jumped to another place
let standing = null;                // { at, up, bearing, pitch, name } when looking around from one place
const stretch = () => standing || night.active ? 1 : settings.stretch;
const halfAngle = fov => Math.tan(fov * Math.PI / 360);
/** Distance from which the usual angle would show as much as the camera does now. */
const reach = () => camera.position.distanceTo(controls.target) * halfAngle(camera.fov) / halfAngle(FAR_FOV);

/** Look around from a place on the map; bearing and pitch in degrees. */
function stand(name, place, up, towards) {
    const bearing = Math.atan2(towards.x - place.x, place.z - towards.z) * 180 / Math.PI;
    standing = { at: place.clone().setY(0), up, bearing, pitch: 10, name };
    takes++;
    journey = null;
    controls.enabled = false;
    camera.fov = STANDING_FOV;
    applySettings();
}

function stopStanding() {
    if (!standing) return false;
    standing = null;
    takes++;
    controls.enabled = true;
    camera.fov = FAR_FOV;
    applySettings();
    return true;
}

const keys = new Set();
const KEYS = { ArrowUp: [0, 1], ArrowDown: [0, -1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };

/** Move over the map with the arrow keys, in the direction of view. */
function walk(elapsed) {
    if (!keys.size) return;
    const [right, ahead] = [...keys].reduce((sum, key) => [sum[0] + KEYS[key][0], sum[1] + KEYS[key][1]], [0, 0]);
    const angle = standing ? standing.bearing * Math.PI / 180 : -controls.getAzimuthalAngle();
    const speed = elapsed * (standing ? 1 : reach() * 0.4);
    const step = new THREE.Vector3(Math.sin(angle) * ahead + Math.cos(angle) * right, 0,
        -Math.cos(angle) * ahead + Math.sin(angle) * right).multiplyScalar(speed);
    const from = standing ? standing.at : controls.target;
    const to = from.clone().add(step);
    if (Math.hypot(to.x, to.z) > RADIUS) return;
    journey = null;
    from.copy(to);
    if (!standing) camera.position.add(step);
    else if (standing.name !== 'on the map') {
        Object.assign(standing, { name: 'on the map', up: EYES_AT_HOME });
        showNote();
    }
    dirty = true;
}

/** Place on the ground under a point of the page, or null for the sky. */
function groundAt(x, y) {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), camera);
    const at = ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), new THREE.Vector3());
    return at && Math.hypot(at.x, at.z) <= RADIUS ? at : null;
}

/** Turn around another place, seen from the same direction. */
function turnAround(target) {
    const now = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    journey = { began: performance.now(), length: 700, now, then: now.clone(), from: controls.target.clone(), target,
        fovs: [camera.fov, camera.fov] };
    draw();
}

/** Direction from the airport to the camera: compass bearing and degrees above the horizon. */
function setView(name, smooth = true) {
    const runway = runwayEnds[$('axis').value];
    if (!runway) return;
    if (stopStanding()) smooth = false;
    const landing = runway.to.clone().sub(runway.from).normalize();
    const bearing = Math.atan2(landing.x, -landing.z) * 180 / Math.PI;
    const view = {
        top: { bearing: 180, above: 89.9, distance: 190, target: [0, 0, 0] },
        angle: { bearing: 205, above: 32, distance: 170, target: [0, 2, 0] },
        side: { bearing: bearing + 90, above: 0, distance: 130, fov: SIDE_FOV, target: [0, 15, 0] },
        along: { bearing: bearing + 180, above: 5, distance: 50, target: [runway.from.x, 0.5 * settings.stretch, runway.from.z] }
    }[name];
    // A narrow window needs more distance for the same width
    const fov = view.fov ?? FAR_FOV;
    const distance = view.distance * Math.max(1, 1.5 / camera.aspect) * halfAngle(FAR_FOV) / halfAngle(fov);
    const offset = new THREE.Vector3().setFromSphericalCoords(distance,
        (90 - view.above) * Math.PI / 180, (180 - view.bearing) * Math.PI / 180);
    const target = new THREE.Vector3(...view.target);
    const now = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    const then = new THREE.Spherical().setFromVector3(offset);
    then.theta = now.theta + Math.atan2(Math.sin(then.theta - now.theta), Math.cos(then.theta - now.theta));
    journey = { began: performance.now(), length: smooth ? 900 : 0, now, then, from: controls.target.clone(), target,
        fovs: [camera.fov, fov] };
    draw();
}

function travel(time) {
    if (!journey) return;
    const part = journey.length ? Math.min((time - journey.began) / journey.length, 1) : 1;
    const smooth = part * part * (3 - 2 * part);
    const mix = name => journey.now[name] + (journey.then[name] - journey.now[name]) * smooth;
    controls.target.lerpVectors(journey.from, journey.target, smooth);
    // What is in view changes evenly, whatever the angle
    const [before, after] = journey.fovs;
    camera.fov = before + (after - before) * smooth;
    const size = journey.now.radius * halfAngle(before)
        + (journey.then.radius * halfAngle(after) - journey.now.radius * halfAngle(before)) * smooth;
    camera.position.setFromSphericalCoords(size / halfAngle(camera.fov), Math.max(mix('phi'), 0.001), mix('theta')).add(controls.target);
    if (part === 1) journey = null;
    dirty = true;
}

// --- Drawing ---------------------------------------------------------------

let dirty = true;
let dragging = false;
let moment = 1;                     // unix time up to which flights are shown
let playing = false;
let speed = 1;
let previous = 0;
const PLAY_SECONDS = 60;            // for the whole period, at speed 1
let picture = null;                 // { width, height, detail } in pixels of the page while a video is made, or else the window

function draw() { dirty = true; }

function frame(time) {
    requestAnimationFrame(frame);
    const elapsed = Math.min(time - previous, 100) / 1000;
    previous = time;
    if (clip.state === 'rendering') return;
    if (clip.state === 'showing') {
        clip.follow(time);
    } else {
        walk(elapsed);
        if (!standing) {
            travel(time);
            controls.update();
        }
    }
    if (playing) {
        moment += elapsed * speed * (end - start) / PLAY_SECONDS;
        if (moment >= end) {
            moment = end;
            playing = false;
        }
        dirty = true;
    }
    clip.note(time);
    if (!dirty || !segments || night.busy) return;
    dirty = false;
    showTime();
    aim();
    if (night.active) {
        showLens();
        return night.show();
    }
    updateTilesSoon();
    paint();
    updateLabels();
}

function aim() {
    const distance = camera.position.distanceTo(controls.target);
    if (standing) {
        camera.position.copy(standing.at).setY(standing.up);
        camera.rotation.set(standing.pitch * Math.PI / 180, -standing.bearing * Math.PI / 180, 0, 'YXZ');
    }
    camera.near = standing ? 0.002 : distance / 100;
    camera.far = standing ? 500 : distance + 1000;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    // Seen level, the map is a line; anything else would only be in the way
    ground.visible = !seenLevel();
}

const seenLevel = () => !standing && controls.getPolarAngle() > 89 * Math.PI / 180;

/** Map, flights and lines, as seen by the camera. */
function paint() {
    uniforms.stretch.value = stretch();
    uniforms.now.value = moment >= end ? 1e9 : moment - segments.since;
    uniforms.trail.value = moment >= end ? 0 : Math.max(60, (end - start) / PLAY_SECONDS * speed * 0.35);
    const level = seenLevel();
    shadowLines.visible = settings.shadow && !level && !standing;
    fixes.visible = settings.fixes;
    fixes.scale.y = stretch();
    pivot.visible = !standing && !level && (dragging || Boolean(journey) || keys.size > 0);
    pivot.position.set(controls.target.x, 0, controls.target.z);
    pivot.scale.setScalar(reach() * 0.008);
    updateScale();

    renderer.setRenderTarget(glow);
    renderer.setClearColor(0, 0);
    renderer.clear();
    renderer.render(tracks, camera);
    renderer.setRenderTarget(null);
    renderer.setClearColor('#0d0f12', 1);
    renderer.clear();
    renderer.render(ground, camera);
    renderer.render(overlay, camera);
    renderer.render(screen, screenCamera);
}

let tileTimer = null;
function updateTilesSoon() {
    tileTimer ??= setTimeout(() => {
        tileTimer = null;
        updateTiles();
        draw();
    }, 150);
}

function resize() {
    if (night.busy || clip.state === 'rendering') return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight;
    const size = renderer.getDrawingBufferSize(new THREE.Vector2());
    glow.setSize(size.x, size.y);
    // Widths are in pixels of the page, also on a sharp screen
    uniforms.size.value.set(innerWidth, innerHeight);
    draw();
}

// --- Settings, legend and time ---------------------------------------------

const hiddenName = name => AT_BRUSSELS ? name : `${CODE} ${name}`;
const isHidden = name => settings.hidden.includes(hiddenName(name));

function applySettings() {
    document.querySelectorAll('[data-setting]').forEach(input => {
        const value = settings[input.dataset.setting];
        if (input.type === 'checkbox') input.checked = value;
        else input.value = value;
    });
    $('period').value = currentPeriod();
    $('dates').hidden = currentPeriod() !== 'custom';
    setText($('ceiling-text'), settings.ceiling >= 25000 ? 'all heights' : `${number(settings.ceiling)} ft`);
    setText($('stretch-text'), String(settings.stretch));
    showNote();

    uniforms.ceiling.value = settings.ceiling >= 25000 ? 1e6 : settings.ceiling * FOOT;
    uniforms.kinds.value = [settings.arrivals, settings.departures, settings.holds].map(Number);
    uniforms.runways.value = Array.from({ length: MAX_RUNWAYS }, (_, i) => Number(!isHidden(RUNWAYS[i])));
    uniforms.colorBy.value = COLORINGS.indexOf(settings.color);
    // One flight must be visible, and a thousand must still show which route is busier
    uniforms.strength.value = Math.min(0.9, 3 / Math.sqrt(Math.max(flights.length, 1))) * 2 ** settings.brightness;
    showLegend();
    draw();
}

function showNote() {
    setText($('note'), standing ? `Standing ${standing.name}, heights to scale`
        : settings.stretch > 1 ? `Heights are drawn ${settings.stretch}× too large` : 'Heights are to scale');
}

function showCounts(data) {
    const count = type => flights.filter(each => each.type === type).length;
    const holding = flights.filter(each => each.holds.length).length;
    setText($('count-arrivals'), number(count(0)));
    setText($('count-departures'), number(count(1)));
    setText($('count-holds'), number(holding));
    const since = data.recorded_since && new Date(data.recorded_since * 1000);
    const notes = [data.pending ? `Working out ${data.pending} more ${data.pending === 1 ? 'day' : 'days'}…` : '',
        data.missing?.length ? `${data.missing.length} ${data.missing.length === 1 ? 'day is' : 'days are'} not in the archive yet.` : ''];
    const text = flights.length ? `${number(count(0) + count(1))} flights, ${stamp(start)} to ${stamp(end)}.` : '';
    setText($('summary'), !AT_BRUSSELS ? [text, ...notes].filter(Boolean).join(' ') || 'No flights in this period.'
        : flights.length ? text
        : since ? `Nothing recorded in this period. The first flight is of ${since.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })}.`
            : 'Nothing recorded yet. Flights appear about half a minute after they are received.');

    const used = data.pressure.map(each => each[1]);
    const uncorrected = flights.filter(each => !each.corrected).length;
    setText($('pressure'), 'Aircraft send their altitude for a standard air pressure. '
        + (used.length ? `Here it is corrected for the real pressure (${Math.round(Math.min(...used))} to ${Math.round(Math.max(...used))} hPa), and shown as height above the airport. ` : '')
        + (uncorrected ? `For ${number(uncorrected)} flights the pressure is not known: they can be drawn hundreds of feet too high or too low.` : ''));
}

function showLegend() {
    $('runways').replaceChildren(...RUNWAYS.flatMap((name, i) => {
        const count = flights.filter(each => each.runway === i && each.type < 2).length;
        if (!count && RUNWAYS.length > PALETTE.length + 1 && !isHidden(name)) return [];
        const button = h('button', { 'aria-pressed': !isHidden(name) },
            h('i', { className: 'swatch', style: { background: settings.color === 'runway' ? COLORS[i] : '#a3a8af' } }),
            name, h('small', {}, number(count)));
        button.onclick = () => {
            settings.hidden = isHidden(name)
                ? settings.hidden.filter(each => each !== hiddenName(name)) : [...settings.hidden, hiddenName(name)];
            save();
            applySettings();
        };
        return [button];
    }));
    const swatches = (names, colors) => names.map((name, i) =>
        h('span', {}, h('i', { className: 'swatch', style: { background: colors[i] } }), name));
    const legend = {
        runway: () => [],
        source: () => swatches(SOURCE_NAMES, SOURCE_COLORS),
        kind: () => swatches(KIND_NAMES.slice(0, flights.some(each => each.type === 2) ? 3 : 2), KIND_COLORS),
        height: () => [
            h('div', { className: 'bar', style: { background: `linear-gradient(90deg, ${Array.from({ length: 11 }, (_, i) => {
                const feet = i * 2500;
                return `hsl(${feet < 10000 ? 25 + feet / 10000 * 115 : 140 + (feet - 10000) / 15000 * 160} 90% 60%)`;
            }).join(', ')})` } }),
            h('div', { className: 'ticks' }, ...['0', '10,000', '25,000 ft'].map(text => h('span', {}, text)))]
    }[settings.color]();
    $('legend').replaceChildren(...legend);
}

const clock = time => new Date(time * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const stamp = time => `${new Date(time * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })} ${clock(time)}`;

function showTime() {
    setText($('time'), stamp(moment));
    setText($('play'), playing ? '❚❚' : '▶');
    $('play').setAttribute('aria-label', playing ? 'Pause' : 'Play');
    if (document.activeElement !== $('position') || playing) {
        $('position').value = (moment - start) / (end - start || 1) * 1000;
    }
}

// --- Night photo -----------------------------------------------------------

const LENSES = [8, 400];            // mm, on a camera with a picture 24 mm high
const night = new Night({
    renderer, code: CODE, draw, resize, stamp,
    segments: () => segments,
    moment: () => moment,
    held: () => clip.active,
    filter: () => JSON.stringify([settings.arrivals, settings.departures, settings.holds, settings.hidden, settings.ceiling]),
    icao: flight => flights[flight].icao,
    shown: (runway, type, hold) => Boolean((type < 2 && uniforms.kinds.value[type] && uniforms.runways.value[runway])
        || (hold && uniforms.kinds.value[2])),
    view: () => ({ position: camera.position, quaternion: camera.quaternion, fov: camera.fov, up: standing?.up })
});

function showLens() {
    const lens = 12 / halfAngle(camera.fov);
    setText($('night-lens'), `${Math.round(lens)} mm`);
    $('night-zoom').value = Math.log(lens / LENSES[0]) / Math.log(LENSES[1] / LENSES[0]);
}

function toggleNight() {
    const on = !night.active;
    night.toggle(on);
    if (on && !standing) standBeside();
    applySettings();
    clip.apply();
}

/** Beside the busiest runway and far enough to see the climb; the place of the first night photo. */
function standBeside() {
    const { from, to } = runwayEnds[$('axis').value];
    const along = to.clone().sub(from).normalize();
    const place = new THREE.Vector3(-along.z, 0, along.x).multiplyScalar(12);
    if (place.z < 0) place.negate();        // from the south, with the polar star above the airport
    stand('beside the airport', place, 0.05, new THREE.Vector3());
    standing.pitch = 15;
}

// --- Recorded clip ---------------------------------------------------------

let turned = 0;                     // angle around the airport that does not jump after a full circle

/** Moment and camera as numbers. */
function pose() {
    const offset = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    turned += Math.atan2(Math.sin(offset.theta - turned), Math.cos(offset.theta - turned));
    const place = standing ? [standing.at.x, standing.at.z, standing.up, standing.bearing, standing.pitch, 0]
        : [...controls.target.toArray(), offset.radius, offset.phi, turned];
    return [(moment - start) / (end - start || 1), speed, takes, Number(Boolean(standing)), camera.fov, ...place];
}

/** The opposite of pose; scale is the part of the height of the window that is in the picture. */
function placeCamera([part, pace, take, onGround, fov, a, b, c, d, e, f], scale = 1) {
    moment = part >= 1 ? end : start + part * (end - start);
    speed = pace;
    camera.fov = 2 * Math.atan(halfAngle(fov) * scale) * 180 / Math.PI;
    if (onGround) {
        if (!standing) standing = { at: new THREE.Vector3(), name: 'on the map' };
        standing.at.set(a, 0, b);
        Object.assign(standing, { up: c, bearing: d, pitch: e });
    } else {
        standing = null;
        controls.target.set(a, b, c);
        camera.position.setFromSphericalCoords(d, Math.max(e, 0.001), f).add(controls.target);
        controls.update();
    }
    dirty = true;
}

/** Put the camera somewhere, and let the user go on from there. */
function look(wanted) {
    const now = [moment, speed];
    if (standing) takes++;
    journey = null;
    placeCamera(wanted);
    [moment, speed] = now;
    controls.enabled = true;
    showNote();
}

/** The view now as a place on a circle; not when standing somewhere. */
function orbit() {
    if (standing) return null;
    const { radius, phi, theta } = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    return { middle: controls.target.toArray(), far: radius, above: 90 - phi * 180 / Math.PI, bearing: 180 - theta * 180 / Math.PI, fov: camera.fov };
}

/** Where landings on the chosen runway come from. */
function approach() {
    const { from, to } = runwayEnds[$('axis').value];
    return { start: from.toArray(), bearing: Math.atan2(from.x - to.x, to.z - from.z) * 180 / Math.PI };
}

/** Take the camera from the user, or give it back as it was. */
function holdCamera(on, before) {
    controls.enableDamping = !on;
    playing = false;
    journey = null;
    dragging = false;
    if (on) {
        controls.enabled = false;
        controls.update();              // the end of the last movement
        return { pose: pose(), standing };
    }
    placeCamera(before.pose);
    standing = before.standing;
    controls.enabled = !standing;
    showNote();
}

const LABEL_COLORS = { height: '#a3a8af', compass: '#a3a8af', fix: '#ffd866' };
let paper = null;

/** One picture of a video, with what the page shows around the view as far as it is wanted. */
async function takePicture({ width, height, unit, lines, seed, title, labels: named }) {
    if (night.active) {
        const view = { position: camera.position.clone(), quaternion: camera.quaternion.clone(), fov: camera.fov, up: standing?.up };
        if (standing) {
            aim();
            view.quaternion.copy(camera.quaternion);
            view.position.copy(camera.position);
        }
        const times = night.shutterTimes();
        night.cancelled = false;
        await night.ready(view, ...times);
        return night.take(view, ...times, lines, seed);
    }
    if (Math.max(width, height) > renderer.capabilities.maxTextureSize) throw new Error('This computer cannot make a picture that large.');
    // Lines and names are as thick and large as on the page; the map may be sharper
    picture = { width: width / unit, height: height / unit, detail: Math.min(height, 1440) };
    try {
        const size = renderer.getDrawingBufferSize(new THREE.Vector2());
        if (size.x !== width || size.y !== height) {
            renderer.setPixelRatio(1);
            renderer.setSize(width, height, false);
            glow.setSize(width, height);
        }
        uniforms.size.value.set(picture.width, picture.height);
        camera.aspect = width / height;
        aim();
        for (let i = 0; !updateTiles() && i < 200; i++) await new Promise(done => setTimeout(done, 50));
        paint();
        if (paper?.width !== width || paper.height !== height) paper = Object.assign(document.createElement('canvas'), { width, height });
        const context = paper.getContext('2d');
        context.setTransform(1, 0, 0, 1, 0, 0);
        context.drawImage(renderer.domElement, 0, 0);
        context.scale(unit, unit);
        if (named) writeLabels(context, title);
        writeTitle(context, title);
        return paper;
    } finally {
        picture = null;
    }
}

function writeLabels(context, title) {
    const size = Math.min(picture.width, picture.height) / 720;
    context.textAlign = 'left';
    context.textBaseline = 'middle';
    placeLabels().forEach(({ element, align, x, y }) => {
        const kind = element.className, text = element.textContent;
        context.font = `${kind === 'runway' ? 600 : 400} 11.5px system-ui, 'Segoe UI', sans-serif`;
        const wide = context.measureText(text).width + 8, [across, down] = align.split(',').map(each => parseFloat(each) / 100);
        const [left, top] = [Math.max(6, x + across * wide), y + down * 16];
        if (title && left < 320 * size && (top < 76 * size || top > picture.height - 64 * size)) return;
        context.fillStyle = '#0d0f12b0';
        context.beginPath();
        context.roundRect(left, top, wide, 16, 4);
        context.fill();
        context.fillStyle = LABEL_COLORS[kind] ?? '#efefef';
        context.fillText(text, left + 4, top + 8);
    });
}

/** Sizes here are for a picture 720 pixels high. The sources have to be named in every picture. */
function writeTitle(context, title) {
    const size = Math.min(picture.width, picture.height) / 720;
    const [width, height] = [picture.width / size, picture.height / size];
    context.scale(size, size);
    context.shadowColor = '#000';
    context.shadowBlur = 6 * size;
    context.textBaseline = 'alphabetic';
    const write = (text, x, y, font, color) => {
        context.font = `${font} system-ui, 'Segoe UI', sans-serif`;
        context.fillStyle = color;
        context.fillText(text, x, y);
    };
    context.textAlign = 'right';
    write('© OpenStreetMap contributors · adsb.fi · adsb.lol', width - 12, height - 10, '10px', '#ffffff90');
    if (title) {
        context.textAlign = 'left';
        write(airportName, 24, 40, '600 20px', '#efefef');
        write(stamp(moment), 24, height - 24, '600 20px', '#efefef');
        const swatches = { kind: [KIND_NAMES.slice(0, 2), KIND_COLORS], source: [SOURCE_NAMES, SOURCE_COLORS] }[settings.color];
        let x = 24;
        swatches?.[0].forEach((name, i) => {
            context.fillStyle = swatches[1][i];
            context.fillRect(x, 56, 14, 4);
            write(name, x + 20, 62, '13px', '#d0d3d8');
            x += context.measureText(name).width + 36;
        });
    }
    context.shadowColor = 'transparent';
}

const clip = new Clip({
    code: CODE, pose, orbit, look, runway: approach, place: placeCamera, hold: holdCamera, take: takePicture, draw, resize,
    ready: () => Boolean(airport) && !night.busy,
    nightShape: () => night.active ? night.settings.shape : null,
    period: () => [start, end].map(time => isoDay(new Date(time * 1000))).filter((day, i, all) => !i || day !== all[0]).join('-to-'),
    play() {
        if (moment >= end) moment = start;
        playing = true;
    },
    pause() { playing = false; }
});

// --- Pointing at a flight --------------------------------------------------

/** The line closest to a point of the page, within a few pixels. */
function pick(x, y) {
    if (!segments) return null;
    const matrix = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements;
    const { from, to, times, kind, flight, count } = segments;
    const { kinds: { value: kinds }, runways: { value: runways }, now: { value: now }, ceiling: { value: ceiling } } = uniforms;
    let best = null, nearest = 64;
    const up = stretch();
    const project = (array, i) => {
        const [a, b, c] = [array[i], array[i + 1] * up, array[i + 2]];
        const w = matrix[3] * a + matrix[7] * b + matrix[11] * c + matrix[15];
        return w < 0.05 ? null : [
            ((matrix[0] * a + matrix[4] * b + matrix[8] * c + matrix[12]) / w + 1) / 2 * innerWidth,
            (1 - (matrix[1] * a + matrix[5] * b + matrix[9] * c + matrix[13]) / w) / 2 * innerHeight];
    };
    for (let i = 0; i < count; i++) {
        const type = kind[4 * i + 1];
        if (!((type < 2 && kinds[type] && runways[kind[4 * i]]) || (kind[4 * i + 3] && kinds[2]))) continue;
        if (times[2 * i] >= now || Math.min(from[3 * i + 1], to[3 * i + 1]) > ceiling) continue;
        const a = project(from, 3 * i);
        if (!a || Math.abs(a[0] - x) > 400 || Math.abs(a[1] - y) > 400) continue;
        const b = project(to, 3 * i);
        if (!b) continue;
        const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
        const part = Math.min(1, Math.max(0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1)));
        const distance = (a[0] + part * dx - x) ** 2 + (a[1] + part * dy - y) ** 2;
        if (distance < nearest) {
            nearest = distance;
            best = { flight: flight[i], time: times[2 * i] + segments.since, other: kind[4 * i + 2],
                feet: (from[3 * i + 1] + (to[3 * i + 1] - from[3 * i + 1]) * part) / FOOT };
        }
    }
    return best;
}

function describe({ flight, time, feet, other }) {
    const info = flights[flight];
    const runway = RUNWAYS[info.runway];
    const what = info.type === 2 ? 'Passing by' : `${info.type ? 'Departure' : 'Arrival'}, ${runway === UNKNOWN ? 'runway not seen' : `runway ${runway}`}`;
    const circles = info.holds.reduce((sum, each) => sum + each[2], 0);
    return [h('strong', {}, info.name), what, h('br'),
        `${stamp(time)}, ${number(feet / 50) === '0' ? 'on the ground' : `${number(Math.round(feet / 50) * 50)} ft up`}`, h('br'),
        `Received by ${other ? 'others' : 'my antenna'}`,
        ...(circles ? [h('br'), `${circles} ${circles === 1 ? 'circle' : 'circles'} in a holding pattern`] : [])];
}

let hoverTimer = null;
function hover(event) {
    const { clientX: x, clientY: y, buttons } = event;
    clearTimeout(hoverTimer);
    if (buttons || playing || night.active || clip.active) return $('tip').hidden = true;
    hoverTimer = setTimeout(() => {
        const found = pick(x, y);
        $('tip').hidden = !found;
        if (!found) return;
        $('tip').replaceChildren(...describe(found));
        $('tip').style.left = `${Math.min(x + 14, innerWidth - $('tip').offsetWidth - 8)}px`;
        $('tip').style.top = `${Math.max(y - $('tip').offsetHeight - 10, 8)}px`;
    }, 40);
}

// --- Controls --------------------------------------------------------------

/** Look around and zoom when standing somewhere; OrbitControls does the rest. */
function bindLooking(canvas) {
    const fingers = new Map();
    const spread = () => {
        const [a, b] = [...fingers.values()];
        return Math.hypot(a[0] - b[0], a[1] - b[1]);
    };
    const zoom = factor => {
        camera.fov = Math.min(90, Math.max(4, camera.fov * factor));
        draw();
    };
    canvas.addEventListener('pointerdown', event => {
        if (!standing) return;
        fingers.set(event.pointerId, [event.clientX, event.clientY]);
        canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener('pointermove', event => {
        const last = fingers.get(event.pointerId);
        if (!last) return;
        const before = fingers.size === 2 && spread();
        fingers.set(event.pointerId, [event.clientX, event.clientY]);
        if (!standing) return;
        if (before) return zoom(before / Math.max(spread(), 1));
        const degrees = camera.fov / innerHeight;
        standing.bearing -= (event.clientX - last[0]) * degrees;
        standing.pitch = Math.min(89, Math.max(-89, standing.pitch + (event.clientY - last[1]) * degrees));
        draw();
    });
    ['pointerup', 'pointercancel'].forEach(name =>
        canvas.addEventListener(name, event => fingers.delete(event.pointerId)));
    canvas.addEventListener('wheel', event => {
        if (!standing) return;
        event.preventDefault();
        zoom(1.001 ** Math.min(300, Math.max(-300, event.deltaY)));
    }, { passive: false });
}

function bind() {
    document.querySelectorAll('[data-setting]').forEach(input => {
        input.oninput = () => {
            const name = input.dataset.setting;
            settings[name] = input.type === 'checkbox' ? input.checked : input.type === 'range' ? input.valueAsNumber : input.value;
            save();
            applySettings();
            if (name === 'own') load();
        };
    });
    const week = midnight(new Date(), -6);
    $('from').value = isoDay(week);
    $('to').value = isoDay(new Date());
    $('period').onchange = () => {
        settings[AT_BRUSSELS ? 'period' : 'otherPeriod'] = $('period').value;
        save();
        applySettings();
        load();
    };
    ['from', 'to'].forEach(id => { $(id).onchange = () => { if ($(id).value) load(); }; });
    document.querySelectorAll('[data-view]').forEach(button => { button.onclick = () => setView(button.dataset.view); });
    $('axis').onchange = () => {
        axisChosen = true;
        setView('along');
    };
    $('stand-tower').onclick = () => {
        // Towards the aircraft that are about to land
        const { from, to } = runwayEnds[$('axis').value];
        stand('in the control tower', toScene(TOWER.lat, TOWER.lon), TOWER.up,
            from.clone().add(from.clone().sub(to).multiplyScalar(3)));
    };
    $('stand-here').onclick = () => {
        if (standing) return;
        const place = controls.target.clone();
        const ahead = new THREE.Vector3(-Math.sin(controls.getAzimuthalAngle()), 0, -Math.cos(controls.getAzimuthalAngle()));
        stand('on the map', place, EYES_AT_HOME, place.clone().add(ahead));
    };
    $('night-open').onclick = () => { if (airport && !night.busy && !clip.active) toggleNight(); };
    $('night-zoom').oninput = () => {
        camera.fov = Math.atan(12 / (LENSES[0] * (LENSES[1] / LENSES[0]) ** $('night-zoom').valueAsNumber)) * 360 / Math.PI;
        draw();
    };
    $('play').onclick = () => {
        if (!playing && moment >= end) moment = start;
        playing = !playing;
        draw();
    };
    $('position').oninput = () => {
        playing = false;
        moment = start + $('position').valueAsNumber / 1000 * (end - start);
        draw();
    };
    $('speed').onclick = () => {
        speed = { 1: 2, 2: 4, 4: 0.25, 0.25: 0.5, 0.5: 1 }[speed];
        setText($('speed'), `${speed}×`);
    };
    const collapse = hidden => {
        $('settings').hidden = hidden;
        setText($('collapse'), hidden ? '+' : '–');
        $('collapse').setAttribute('aria-expanded', !hidden);
        draw();
    };
    $('collapse').onclick = () => collapse(!$('settings').hidden);
    if (innerWidth <= 760) collapse(true);

    const canvas = renderer.domElement;
    let pressed = null;
    controls.addEventListener('change', draw);
    controls.addEventListener('start', () => { journey = null; dragging = true; });
    controls.addEventListener('end', () => { dragging = false; draw(); });
    canvas.addEventListener('dblclick', event => {
        const at = groundAt(event.clientX, event.clientY);
        if (!at) return;
        if (standing) stand('on the map', at, EYES_AT_HOME, at.clone().add(at.clone().sub(standing.at)));
        else turnAround(at);
    });
    bindLooking(canvas);
    addEventListener('keydown', event => {
        if (!KEYS[event.key] || event.target.closest('input, select')) return;
        event.preventDefault();
        keys.add(event.key);
    });
    addEventListener('keyup', event => { if (keys.delete(event.key)) draw(); });
    addEventListener('blur', () => keys.clear());
    canvas.addEventListener('pointermove', hover);
    canvas.addEventListener('pointerleave', () => { clearTimeout(hoverTimer); $('tip').hidden = true; });
    canvas.addEventListener('pointerdown', event => { pressed = [event.clientX, event.clientY]; });
    canvas.addEventListener('click', event => {
        if (!pressed || Math.hypot(event.clientX - pressed[0], event.clientY - pressed[1]) > 4) return;
        if (night.active) return;
        const found = pick(event.clientX, event.clientY);
        uniforms.chosen.value = found && found.flight !== uniforms.chosen.value ? found.flight : -1;
        draw();
    });
    addEventListener('resize', resize);
}

bind();
resize();
applySettings();
await offerAirports().catch(console.error);
if (!AT_BRUSSELS && !newestDay) setText($('summary'), 'Other airports need the worldwide archive on the receiver computer.');
else load();
requestAnimationFrame(frame);
setInterval(() => {
    // New flights, when the period is not over yet
    if (!document.hidden && !playing && !night.busy && !clip.active && chosenPeriod()[1] > Date.now() / 1000) load(true);
}, 60000);
