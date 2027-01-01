// Land around the camera for the night photos: hills, fields seen from space,
// and the lamps of roads, towns and airports.
//
// Heights: Terrain Tiles on AWS (Mapzen and others). Fields: EOxCloudless 2016.
// Roads: OpenFreeMap. Light of towns: NASA Black Marble 2016.

import * as THREE from 'three';

const KM_PER_DEGREE = 111.195;
const HEIGHTS = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png';
const FIELDS = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg';
const TOWNS = 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_Black_Marble/default/2016-01-01/GoogleMapsCompatible_Level8/{z}/{y}/{x}.png';
const ROADS = 'https://tiles.openfreemap.org/planet';
// Zoom level and number of tiles in each direction, detailed land first
const LEVELS = [[13, 5], [10, 5], [8, 3]];
const TILE = 256, GRID = 255;
const TOWN_ZOOM = 8, TOWN_TILES = 3, TOWN_REACH = 75;       // km
const ROAD_ZOOM = 13, ROAD_TILES = 5;
const LAMP_DISTANCE = { motorway: 0.06, trunk: 0.05, primary: 0.04, secondary: 0.045, tertiary: 0.05, minor: 0.055, service: 0.09 };
const ORANGE = [1, 0.58, 0.26], WHITE = [1, 0.86, 0.68];
export const MOST_LAMPS = 120000;

/** The same numbers every time, so that a photo does not change. */
export function dice(seed) {
    return () => {
        seed = (seed + 0x6d2b79f5) | 0;
        let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

// --- Vector tiles ----------------------------------------------------------

/** Lines and areas of the wanted layers: [{ layer, kind, rings }], with places from 0 to 1 in the tile. */
export function readVectorTile(bytes, wanted) {
    const text = new TextDecoder();
    const fields = function* (from, to) {
        let at = from;
        const number = () => {
            let value = 0, scale = 1, byte;
            do { byte = bytes[at++]; value += (byte & 127) * scale; scale *= 128; } while (byte & 128);
            return value;
        };
        while (at < to) {
            const key = number(), type = key & 7;
            if (type === 0) yield [key >> 3, number(), 0];
            else if (type === 2) { const size = number(); at += size; yield [key >> 3, at - size, at]; }
            else { at += type === 1 ? 8 : 4; yield [key >> 3, 0, 0]; }
        }
    };
    const numbers = (from, to) => {
        const all = [];
        let value = 0, scale = 1;
        for (let at = from; at < to; at++) {
            value += (bytes[at] & 127) * scale;
            scale *= 128;
            if (!(bytes[at] & 128)) { all.push(value); value = 0; scale = 1; }
        }
        return all;
    };
    const string = (from, to) => text.decode(bytes.subarray(from, to));
    const found = [];
    for (const [field, start, end] of fields(0, bytes.length)) {
        if (field !== 3) continue;
        let name = '', extent = 4096;
        const keys = [], values = [], features = [];
        for (const [part, a, b] of fields(start, end)) {
            if (part === 1) name = string(a, b);
            else if (part === 2) features.push([a, b]);
            else if (part === 3) keys.push(string(a, b));
            else if (part === 4) {
                let value = null;
                for (const [kind, c, d] of fields(a, b)) if (kind === 1) value = string(c, d);
                values.push(value);
            } else if (part === 5) extent = a;
        }
        if (!wanted.includes(name)) continue;
        features.forEach(([a, b]) => {
            let tags = [], shape = [];
            for (const [part, c, d] of fields(a, b)) {
                if (part === 2) tags = numbers(c, d);
                else if (part === 4) shape = numbers(c, d);
            }
            const info = {};
            for (let i = 0; i < tags.length; i += 2) info[keys[tags[i]]] = values[tags[i + 1]];
            const rings = [];
            let x = 0, y = 0;
            const signed = value => value % 2 ? -(value + 1) / 2 : value / 2;
            for (let i = 0; i < shape.length;) {
                const command = shape[i] & 7, count = shape[i++] >> 3;
                if (command === 7) { const ring = rings.at(-1); ring.push(ring[0]); continue; }
                for (let n = 0; n < count; n++) {
                    x += signed(shape[i++]);
                    y += signed(shape[i++]);
                    if (command === 1) rings.push([]);
                    rings.at(-1).push([x / extent, y / extent]);
                }
            }
            found.push({ layer: name, kind: info.class, tunnel: info.brunnel === 'tunnel', rings });
        });
    }
    return found;
}

// --- Land ------------------------------------------------------------------

const url = (pattern, z, x, y) => pattern.replace('{z}', z).replace('{x}', x).replace('{y}', y);

async function picture(address) {
    const response = await fetch(address);
    if (!response.ok) throw new Error(`${response.status} ${address}`);
    return createImageBitmap(await response.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
}

export class Land {
    /** airport: { place: [lat, lon], elevation in ft, runways }; common: shader text and uniforms shared by all. */
    constructor(airport, common, changed) {
        this.airport = airport;
        this.changed = changed;
        this.east = KM_PER_DEGREE * Math.cos(airport.place[0] * Math.PI / 180);
        this.base = airport.elevation * 0.3048;         // m
        this.levels = LEVELS.map(([z, tiles], i) => this.level(z, tiles, i, common));
        this.meshes = new THREE.Group();
        this.meshes.add(...this.levels.map(level => level.mesh));
        this.lamps = null;
        this.glow = Array(16).fill(0);                  // light of towns in each direction
        this.hills = this.lit = false;
        this.busy = 0;
        this.failed = false;
        this.place = null;
        this.roads = new Map();
    }

    tileAt(z, x, zSouth) {
        const lat = this.airport.place[0] - zSouth / KM_PER_DEGREE, lon = this.airport.place[1] + x / this.east;
        return [(lon + 180) / 360 * 2 ** z, (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * 2 ** z];
    }

    /** Scene kilometres of a place in tile numbers. */
    sceneAt(z, column, row) {
        const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * row / 2 ** z))) * 180 / Math.PI;
        return [(column / 2 ** z * 360 - 180 - this.airport.place[1]) * this.east, -(lat - this.airport.place[0]) * KM_PER_DEGREE];
    }

    level(z, tiles, index, { vertex, fragment, uniforms }) {
        const size = tiles * TILE;
        const geometry = new THREE.PlaneGeometry(1, 1, GRID, GRID);
        geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(), Infinity);
        const own = {
            heights: { value: null }, fields: { value: null }, box: { value: new THREE.Vector4() },
            inner: { value: new THREE.Vector4(1, 1, 0, 0) }, hilly: { value: 0 }, painted: { value: 0 },
            cells: { value: size }, sunk: { value: index * 0.004 }
        };
        const mesh = new THREE.Mesh(geometry, new THREE.ShaderMaterial({
            uniforms: { ...uniforms, ...own }, vertexShader: vertex, fragmentShader: fragment, side: THREE.DoubleSide
        }));
        mesh.frustumCulled = false;
        return { z, tiles, size, mesh, own, corner: null, heights: null, request: 0 };
    }

    /** Height of the land in km above the airport; 0 when it is not known or not wanted. */
    height(x, z) {
        if (!this.hills) return 0;
        for (const level of this.levels) {
            if (!level.heights) continue;
            const [column, row] = this.tileAt(level.z, x, z);
            const [i, j] = [(column - level.corner[0]) * TILE - 0.5, (row - level.corner[1]) * TILE - 0.5];
            if (i < 0 || j < 0 || i >= level.size - 1 || j >= level.size - 1) continue;
            const [a, b] = [Math.floor(i), Math.floor(j)], at = b * level.size + a;
            const mix = (p, q, part) => p + (q - p) * part;
            return mix(mix(level.heights[at], level.heights[at + 1], i - a),
                mix(level.heights[at + level.size], level.heights[at + level.size + 1], i - a), j - b);
        }
        return 0;
    }

    /** Fetch what is needed around a place, when it is wanted. */
    update(x, z, hills, lit) {
        const on = this.hills !== hills || this.lit !== lit;
        this.hills = hills;
        this.lit = lit;
        this.levels.forEach(level => {
            const [column, row] = this.tileAt(level.z, x, z);
            const half = level.tiles / 2;
            const corner = [column, row].map((each, i) => {
                const old = level.corner?.[i];
                // Only when the camera has left the middle
                return old !== undefined && Math.abs(each - old - half) < 1.2 ? old : Math.round(each - half);
            });
            if (!level.corner || corner.some((each, i) => each !== level.corner[i])) {
                level.corner = corner;
                level.heights = null;
                level.loaded = false;
                level.request++;
                const [west, north] = this.sceneAt(level.z, ...corner);
                const [east, south] = this.sceneAt(level.z, corner[0] + level.tiles, corner[1] + level.tiles);
                level.own.box.value.set(west, north, east, south);
                level.own.hilly.value = level.own.painted.value = 0;
            }
            if (hills && !level.loaded) {
                level.loaded = true;
                this.load(level);
            }
            level.own.hilly.value = Number(hills && Boolean(level.heights));
            level.own.painted.value = Number(hills && Boolean(level.own.fields.value) && level.paintedFor === level.request);
        });
        this.levels.forEach((level, i) => {
            if (i) level.own.inner.value.copy(this.levels[i - 1].own.box.value);
        });
        const moved = !this.place || Math.hypot(x - this.place[0], z - this.place[1]) > 1.5;
        if (moved) this.place = [x, z];
        if (lit && (moved || on || !this.lamps)) this.light();
        else if (on) this.changed();
    }

    async work(task) {
        this.busy++;
        this.changed();
        try {
            await task();
        } catch (error) {
            console.error(error);
            this.failed = true;
        } finally {
            this.busy--;
            this.changed();
        }
    }

    async mosaic(pattern, z, corner, tiles) {
        const canvas = new OffscreenCanvas(tiles * TILE, tiles * TILE);
        const context = canvas.getContext('2d', { willReadFrequently: true });
        const wrap = 2 ** z;
        await Promise.all(Array.from({ length: tiles * tiles }, async (_, i) => {
            const [dx, dy] = [i % tiles, Math.floor(i / tiles)];
            if (corner[1] + dy < 0 || corner[1] + dy >= wrap) return;
            const address = url(pattern, z, (corner[0] + dx + wrap) % wrap, corner[1] + dy);
            try {
                const image = await picture(address).catch(() => picture(address));
                context.drawImage(image, dx * TILE, dy * TILE, TILE, TILE);
            } catch (error) {
                console.error(address, error);      // the rest can still be shown
                this.failed = true;
            }
        }));
        return context.getImageData(0, 0, canvas.width, canvas.height).data;
    }

    load(level) {
        const mine = level.request, { z, corner, tiles, size, own } = level;
        this.work(async () => {
            const data = await this.mosaic(HEIGHTS, z, corner, tiles);
            if (mine !== level.request) return;
            const heights = new Float32Array(size * size);
            for (let i = 0; i < heights.length; i++) {
                const metres = data[4 * i + 3] ? data[4 * i] * 256 + data[4 * i + 1] + data[4 * i + 2] / 256 - 32768 : 0;
                heights[i] = (Math.max(metres, -12) - this.base) / 1000;        // not the bottom of the sea
            }
            level.heights = heights;
            own.heights.value?.dispose();
            own.heights.value = new THREE.DataTexture(heights, size, size, THREE.RedFormat, THREE.FloatType);
            own.heights.value.needsUpdate = true;
            own.hilly.value = Number(this.hills);
            if (this.lit && this.lamps) this.stand();
        });
        this.work(async () => {
            const data = await this.mosaic(FIELDS, z, corner, tiles);
            if (mine !== level.request) return;
            own.fields.value?.dispose();
            const texture = new THREE.DataTexture(new Uint8Array(data.buffer), size, size, THREE.RGBAFormat);
            texture.colorSpace = THREE.SRGBColorSpace;
            texture.generateMipmaps = true;
            texture.minFilter = THREE.LinearMipmapLinearFilter;
            texture.magFilter = THREE.LinearFilter;
            texture.anisotropy = 8;
            texture.needsUpdate = true;
            own.fields.value = texture;
            level.paintedFor = mine;
            own.painted.value = Number(this.hills);
        });
    }

    // --- Lamps ---

    async towns() {
        const [column, row] = this.tileAt(TOWN_ZOOM, ...this.place);
        const corner = [Math.floor(column) - 1, Math.floor(row) - 1];
        if (this.town && corner.every((each, i) => each === this.town.corner[i])) return this.town;
        const data = await this.mosaic(TOWNS, TOWN_ZOOM, corner, TOWN_TILES);
        return this.town = { corner, data };
    }

    /** Light of a town at a place, 0 to 1. */
    bright(x, z) {
        const size = TOWN_TILES * TILE, [column, row] = this.tileAt(TOWN_ZOOM, x, z);
        const [i, j] = [Math.floor((column - this.town.corner[0]) * TILE), Math.floor((row - this.town.corner[1]) * TILE)];
        if (i < 0 || j < 0 || i >= size || j >= size) return 0;
        return this.brightness(4 * (j * size + i));
    }

    brightness(at) {
        const { data } = this.town;
        // Land without lamps is dark blue in this picture
        return Math.min(1, Math.max(0, (0.6 * data[at] + 0.4 * data[at + 1]) / 255 - 0.13) * 1.5);
    }

    async roadTile(x, y) {
        const key = `${x}/${y}`;
        if (!this.roads.has(key)) {
            this.pattern ??= fetch(ROADS).then(response => response.json()).then(answer => answer.tiles[0]);
            this.roads.set(key, this.pattern.then(async pattern => {
                const response = await fetch(url(pattern, ROAD_ZOOM, x, y));
                if (!response.ok) throw new Error(`${response.status} roads`);
                return readVectorTile(new Uint8Array(await response.arrayBuffer()), ['transportation', 'aeroway']);
            }).catch(error => { this.roads.delete(key); throw error; }));
        }
        return this.roads.get(key);
    }

    light() {
        const mine = this.lighting = (this.lighting || 0) + 1;
        this.work(async () => {
            const [x, z] = this.place;
            await this.towns();
            const wanted = new Map();
            const half = (ROAD_TILES - 1) / 2;
            [[x, z], [0, 0]].forEach(place => {
                const [column, row] = this.tileAt(ROAD_ZOOM, ...place).map(Math.floor);
                for (let dx = -half; dx <= half; dx++) for (let dy = -half; dy <= half; dy++) {
                    wanted.set(`${column + dx}/${row + dy}`, [column + dx, row + dy]);
                }
            });
            const places = [...wanted.values()];
            const tiles = await Promise.allSettled(places.map(each => this.roadTile(...each)));
            if (mine !== this.lighting) return;
            const covered = new Set(places.filter((_, i) => tiles[i].status === 'fulfilled').map(each => each.join('/')));
            if (covered.size < places.length) this.failed = true;
            this.lamps = [[...this.runwayLamps()], ...tiles.map(({ value }, i) => value ? this.roadLamps(value, places[i]) : []),
                this.townLamps(covered)].flat().slice(0, MOST_LAMPS);
            this.skyGlow();
            this.stand();
        });
    }

    /** Lamps along the roads of a tile, where the photo from space shows light. */
    roadLamps(features, [column, row]) {
        const random = dice(column * 73856093 ^ row * 19349663), lamps = [];
        const place = ([u, v]) => this.sceneAt(ROAD_ZOOM, column + u, row + v);
        const inside = ([u, v]) => u >= 0 && v >= 0 && u < 1 && v < 1;      // tiles overlap a little
        features.forEach(({ layer, kind, rings, tunnel }) => {
            if (layer === 'aeroway') {
                // Bright lamps on masts at the edge of the aprons
                if (kind === 'apron') rings.forEach(ring => ring.forEach(each => {
                    if (inside(each) && random() < 0.35) lamps.push([...place(each), 0.02, 2.2 + 2 * random(), WHITE]);
                }));
                return;
            }
            const step = LAMP_DISTANCE[kind];
            if (!step || tunnel) return;
            const color = random() < 0.55 ? ORANGE : WHITE;
            rings.forEach(ring => {
                let left = step * random();
                for (let i = 1; i < ring.length; i++) {
                    const [a, b] = [place(ring[i - 1]), place(ring[i])];
                    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
                    for (; left < length; left += step) {
                        const part = left / length;
                        if (!inside([0, 1].map(k => ring[i - 1][k] + (ring[i][k] - ring[i - 1][k]) * part))) continue;
                        const [x, z] = [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
                        if (random() > this.bright(x, z) * 2) continue;
                        lamps.push([x, z, 0.008, 0.3 + 0.5 * random(), color]);
                    }
                    left -= length;
                }
            });
        });
        return lamps;
    }

    /** Further away, one lamp for a group of them. */
    townLamps(covered) {
        const size = TOWN_TILES * TILE, random = dice(7), lamps = [];
        const { corner } = this.town;
        for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
            const light = this.brightness(4 * (j * size + i));
            if (light <= 0.02) continue;
            const spot = [corner[0] + (i + random()) / TILE, corner[1] + (j + random()) / TILE];
            const [x, z] = this.sceneAt(TOWN_ZOOM, ...spot);
            const far = Math.hypot(x - this.place[0], z - this.place[1]);
            const scale = 2 ** (ROAD_ZOOM - TOWN_ZOOM);
            if (far > TOWN_REACH || covered.has(spot.map(each => Math.floor(each * scale)).join('/'))) continue;
            const count = Math.min(6, light * 260 / (far + 12));
            for (let n = 0; n < Math.floor(count + random()); n++) {
                lamps.push([x + (random() - 0.5) * 0.4, z + (random() - 0.5) * 0.4, 0.01, 1 + 4 * light * random(),
                    random() < 0.6 ? ORANGE : WHITE]);
            }
        }
        return lamps.sort((a, b) => Math.hypot(a[0] - this.place[0], a[1] - this.place[1]) - Math.hypot(b[0] - this.place[0], b[1] - this.place[1]));
    }

    *runwayLamps() {
        for (const { ends } of this.airport.runways) {
            const [a, b] = ends.map(([lat, lon]) =>
                [(lon - this.airport.place[1]) * this.east, -(lat - this.airport.place[0]) * KM_PER_DEGREE]);
            const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
            const [u, v] = [(b[0] - a[0]) / length, (b[1] - a[1]) / length];
            const at = (along, beside) => [a[0] + u * along - v * beside, a[1] + v * along + u * beside];
            for (let along = 0; along <= length; along += 0.06) {
                for (const side of [-0.025, 0.025]) yield [...at(along, side), 0.001, 0.7, WHITE];
            }
            for (let beside = -0.022; beside < 0.023; beside += 0.006) {
                yield [...at(0, beside), 0.001, 0.8, [0.15, 1, 0.45]];
                yield [...at(length, beside), 0.001, 0.8, [0.15, 1, 0.45]];
            }
            for (let out = 0.03; out <= 0.9; out += 0.03) {
                yield [...at(-out, 0), 0.003, 1.2, WHITE];
                yield [...at(length + out, 0), 0.003, 1.2, WHITE];
            }
        }
    }

    /** Light of all towns on the sky, in sixteen directions from the camera. */
    skyGlow() {
        const size = TOWN_TILES * TILE, sums = Array(16).fill(0);
        for (let j = 0; j < size; j += 3) for (let i = 0; i < size; i += 3) {
            const light = this.brightness(4 * (j * size + i));
            if (!light) continue;
            const [x, z] = this.sceneAt(TOWN_ZOOM, this.town.corner[0] + i / TILE, this.town.corner[1] + j / TILE);
            const [dx, dz] = [x - this.place[0], z - this.place[1]];
            const direction = (Math.atan2(dx, -dz) / Math.PI * 8 + 16) % 16;
            const power = light / (Math.hypot(dx, dz) + 4) ** 1.5;
            // Spread over its neighbours
            [-2, -1, 0, 1, 2, 3].forEach(step => {
                const other = Math.floor(direction) + step, apart = Math.abs(other - direction);
                if (apart < 2.5) sums[(other + 16) % 16] += power * (1 - apart / 2.5);
            });
        }
        this.glow = sums.map(sum => Math.min(2, sum / 22));
    }

    /** Put the lamps on the land. */
    stand() {
        const { lamps } = this;
        this.lampData = { place: new Float32Array(lamps.length * 4), color: new Float32Array(lamps.length * 3) };
        lamps.forEach(([x, z, up, power, color], i) => {
            this.lampData.place.set([x, this.height(x, z) + up, z, power], 4 * i);
            this.lampData.color.set(color, 3 * i);
        });
        this.lampsChanged = true;
    }
}
