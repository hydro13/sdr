// Where the stars, planets, sun and moon are, for a place and a moment.
// Only calculations, so they can be tested without a browser.
//
// Formulas: Jean Meeus, Astronomical Algorithms. Planets: E. M. Standish (JPL),
// approximate elements for 1800 to 2050.
// Equatorial vectors: x to the equinox, z to the north pole. Local vectors are
// as in the scene: x east, y up, z south.

const RAD = Math.PI / 180;
const sin = degrees => Math.sin(degrees * RAD);
const cos = degrees => Math.cos(degrees * RAD);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const size = Math.hypot(...a); return a.map(each => each / size); };
const EARTH = 6378.14;                          // km
const AU = 149597870.7;
const CLOCK_DRIFT = 69;                         // s between universal and even time, about right for years around 2026

/** Julian centuries since 2000, of a unix time. */
const centuries = time => (time / 86400 + 2440587.5 - 2451545) / 36525;
const evenCenturies = time => centuries(time + CLOCK_DRIFT);
const obliquity = T => 23.439291 - 0.0130042 * T;

/** Ecliptic longitude and latitude in degrees to an equatorial vector. */
function equatorial(lon, lat, T) {
    const [x, y, z] = [cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)];
    const tilt = obliquity(T);
    return [x, y * cos(tilt) - z * sin(tilt), y * sin(tilt) + z * cos(tilt)];
}

export const fromDegrees = (ra, dec) => [cos(dec) * cos(ra), cos(dec) * sin(ra), sin(dec)];
export const toDegrees = ([x, y, z]) =>
    [(Math.atan2(y, x) / RAD + 360) % 360, Math.atan2(z, Math.hypot(x, y)) / RAD];

/** Degrees the sky has turned above a longitude. */
export function siderealTime(time, lon) {
    const T = centuries(time);
    const turned = 280.46061837 + 360.98564736629 * T * 36525 + 0.000387933 * T * T + lon;
    return ((turned % 360) + 360) % 360;
}

/** Turns a vector of the year 2000 into one of the date: the axis of the earth moves. */
export function precession(time) {
    const T = evenCenturies(time);
    const a = 0.6406161 * T + 0.0000839 * T * T, b = 0.6406161 * T + 0.0003041 * T * T, c = 0.556753 * T - 0.0001185 * T * T;
    const rows = [
        [cos(a) * cos(b) * cos(c) - sin(a) * sin(b), -sin(a) * cos(b) * cos(c) - cos(a) * sin(b), -cos(b) * sin(c)],
        [cos(a) * sin(b) * cos(c) + sin(a) * cos(b), -sin(a) * sin(b) * cos(c) + cos(a) * cos(b), -sin(b) * sin(c)],
        [cos(a) * sin(c), -sin(a) * sin(c), cos(c)]];
    return vector => rows.map(row => dot(row, vector));
}

/** Equatorial vector of the date to a direction in the scene. */
export function toLocal(vector, time, lat, lon) {
    const turned = siderealTime(time, lon);
    const south = vector[0] * cos(turned) + vector[1] * sin(turned);      // towards the meridian
    const east = -vector[0] * sin(turned) + vector[1] * cos(turned);
    return [east, south * cos(lat) + vector[2] * sin(lat), south * sin(lat) - vector[2] * cos(lat)];
}

/** Degrees above the horizon and compass bearing of a direction in the scene. */
export const altitude = ([x, y, z]) => Math.atan2(y, Math.hypot(x, z)) / RAD;
export const bearing = ([x, , z]) => (Math.atan2(x, -z) / RAD + 360) % 360;

/** The air bends light, so that low things are seen a little higher. */
export function lift(direction) {
    const low = altitude(direction);
    if (low < -1) return direction;
    const high = low + 1.02 / Math.tan((low + 10.3 / (low + 5.11)) * RAD) / 60;
    const flat = Math.hypot(direction[0], direction[2]) || 1;
    return [direction[0] / flat * cos(high), sin(high), direction[2] / flat * cos(high)];
}

/** Direction and distance (km) of the sun. */
export function sun(time) {
    const T = evenCenturies(time);
    const mean = 357.52911 + 35999.05029 * T - 0.0001537 * T * T;
    const center = (1.914602 - 0.004817 * T) * sin(mean) + (0.019993 - 0.000101 * T) * sin(2 * mean) + 0.000289 * sin(3 * mean);
    const lon = 280.46646 + 36000.76983 * T + 0.0003032 * T * T + center - 0.00569 - 0.00478 * sin(125.04 - 1934.136 * T);
    const e = 0.016708634 - 0.000042037 * T;
    return { at: equatorial(lon, 0, T), distance: 1.000001018 * (1 - e * e) / (1 + e * cos(mean + center)) * AU };
}

// Largest terms of the movement of the moon: times of D, M, M', F; longitude in 1e-6 degrees, distance in m
const MOON = [
    [0, 0, 1, 0, 6288774, -20905355], [2, 0, -1, 0, 1274027, -3699111], [2, 0, 0, 0, 658314, -2955968],
    [0, 0, 2, 0, 213618, -569925], [0, 1, 0, 0, -185116, 48888], [0, 0, 0, 2, -114332, -3149],
    [2, 0, -2, 0, 58793, 246158], [2, -1, -1, 0, 57066, -152138], [2, 0, 1, 0, 53322, -170733],
    [2, -1, 0, 0, 45758, -204586], [0, 1, -1, 0, -40923, -129620], [1, 0, 0, 0, -34720, 108743],
    [0, 1, 1, 0, -30383, 104755], [2, 0, 0, -2, 15327, 10321], [0, 0, 1, 2, -12528, 0], [0, 0, 1, -2, 10980, 79661],
    [4, 0, -1, 0, 10675, -34782], [0, 0, 3, 0, 10034, -23210], [4, 0, -2, 0, 8548, -21636], [2, 1, -1, 0, -7888, 24208],
    [2, 1, 0, 0, -6766, 30824], [1, 0, -1, 0, -5163, -8379], [1, 1, 0, 0, 4987, -16675], [2, -1, 1, 0, 4036, -12831],
    [2, 0, 2, 0, 3994, -10445], [4, 0, 0, 0, 3861, -11650], [2, 0, -3, 0, 3665, 14403]];
const MOON_LATITUDE = [
    [0, 0, 0, 1, 5128122], [0, 0, 1, 1, 280602], [0, 0, 1, -1, 277693], [2, 0, 0, -1, 173237], [2, 0, -1, 1, 55413],
    [2, 0, -1, -1, 46271], [2, 0, 0, 1, 32573], [0, 0, 2, 1, 17198], [2, 0, 1, -1, 9266], [0, 0, 2, -1, 8822],
    [2, -1, 0, -1, 8216], [2, 0, -2, -1, 4324], [2, 0, 1, 1, 4200], [2, 1, 0, -1, -3359]];

/** Direction and distance (km) of the moon from the middle of the earth. */
export function moon(time) {
    const T = evenCenturies(time);
    const mean = 218.3164477 + 481267.88123421 * T - 0.0015786 * T * T;
    const angles = [297.8501921 + 445267.1114034 * T - 0.0018819 * T * T, 357.5291092 + 35999.0502909 * T,
        134.9633964 + 477198.8675055 * T + 0.0087414 * T * T, 93.272095 + 483202.0175233 * T - 0.0036539 * T * T];
    const E = 1 - 0.002516 * T;
    const angle = term => angles.reduce((sum, each, i) => sum + each * term[i], 0);
    const size = (term, i) => term[i] * E ** Math.abs(term[1]);
    const lon = MOON.reduce((sum, term) => sum + size(term, 4) * sin(angle(term)), 0)
        + 3958 * sin(119.75 + 131.849 * T) + 1962 * sin(mean - angles[3]) + 318 * sin(53.09 + 479264.29 * T);
    const lat = MOON_LATITUDE.reduce((sum, term) => sum + size(term, 4) * sin(angle(term)), 0)
        - 2235 * sin(mean) + 382 * sin(313.45 + 481266.484 * T) + 127 * sin(mean - angles[2]) - 115 * sin(mean + angles[2]);
    return {
        longitude: (((mean + lon / 1e6) % 360) + 360) % 360, latitude: lat / 1e6,
        at: equatorial(mean + lon / 1e6 - 0.00478 * sin(125.04 - 1934.136 * T), lat / 1e6, T),
        distance: 385000.56 + MOON.reduce((sum, term) => sum + size(term, 5) * cos(angle(term)), 0) / 1000
    };
}

/** The moon as seen from a place: direction, direction of the sun from there, size and lit part. */
export function moonFrom(time, lat, lon) {
    const { at, distance } = moon(time);
    const real = toLocal(at, time, lat, lon).map(each => each * distance);
    real[1] -= EARTH;                           // from the surface instead of the middle
    const far = Math.hypot(...real);
    const day = sun(time);
    const light = toLocal(day.at, time, lat, lon).map((each, i) => each * day.distance - real[i]);
    return {
        direction: lift(unit(real)), light: unit(light), radius: Math.asin(1737.4 / far) / RAD,
        lit: (1 - dot(unit(real), unit(light))) / 2
    };
}

// a, e, inclination, mean longitude, perihelion, node; each with its change per century; magnitude at 1 AU
const PLANETS = {
    Mercury: [0.38709927, 0, 0.20563593, 0.00001906, 7.00497902, -0.00594749, 252.2503235, 149472.67411175, 77.45779628, 0.16047689, 48.33076593, -0.12534081, -0.4, 0.038],
    Venus: [0.72333566, 0, 0.00677672, -0.00004107, 3.39467605, -0.0007889, 181.9790995, 58517.81538729, 131.60246718, 0.00268329, 76.67984255, -0.27769418, -4.4, 0.013],
    Mars: [1.52371034, 0, 0.0933941, 0.00007882, 1.84969142, -0.00813131, -4.55343205, 19140.30268499, -23.94362959, 0.44441088, 49.55953891, -0.29257343, -1.52, 0.016],
    Jupiter: [5.202887, -0.00011607, 0.04838624, -0.00013253, 1.30439695, -0.00183714, 34.39644051, 3034.74612775, 14.72847983, 0.21252668, 100.47390909, 0.20469106, -9.4, 0.005],
    Saturn: [9.53667594, -0.0012506, 0.05386179, -0.00050991, 2.48599187, 0.00193609, 49.95424423, 1222.49362201, 92.59887831, -0.41897216, 113.66242448, -0.28867794, -8.6, 0.03]
};
const EARTH_ORBIT = [1.00000261, 0, 0.01671123, -0.00004392, -0.00001531, -0.01294668, 100.46457166, 35999.37244981, 102.93768193, 0.32327364, 0, 0];

function orbit(elements, T) {
    const [a, e, tilt, mean, perihelion, node] = [0, 2, 4, 6, 8, 10].map(i => elements[i] + elements[i + 1] * T);
    const M = (mean - perihelion) * RAD;
    let E = M;
    for (let i = 0; i < 12; i++) E += (M - E + e * Math.sin(E)) / (1 - e * Math.cos(E));
    const [x, y] = [a * (Math.cos(E) - e), a * Math.sqrt(1 - e * e) * Math.sin(E)];
    const w = perihelion - node;
    const [p, q] = [x * cos(w) - y * sin(w), x * sin(w) + y * cos(w)];
    return [p * cos(node) - q * cos(tilt) * sin(node), p * sin(node) + q * cos(tilt) * cos(node), q * sin(tilt)];
}

/** Planets that can be seen without a telescope: name, equatorial vector of the date, magnitude. */
export function planets(time) {
    const T = evenCenturies(time), turn = precession(time);
    return Object.entries(PLANETS).map(([name, elements]) => {
        const earth = orbit(EARTH_ORBIT, T);
        let from = orbit(elements, T).map((each, i) => each - earth[i]);
        // Light was on its way for some minutes
        from = orbit(elements, T - Math.hypot(...from) * 499 / 86400 / 36525).map((each, i) => each - earth[i]);
        const sunward = from.map((each, i) => each + earth[i]);
        const [near, far] = [Math.hypot(...from), Math.hypot(...sunward)];
        const phase = Math.acos(dot(unit(from), unit(sunward))) / RAD;
        const [x, y, z] = unit(from), tilt = 23.43928;
        return {
            name, at: turn([x, y * cos(tilt) - z * sin(tilt), y * sin(tilt) + z * cos(tilt)]),
            magnitude: elements[12] + 5 * Math.log10(near * far) + elements[13] * phase
        };
    });
}
