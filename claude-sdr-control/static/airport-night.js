// The routes as a photo with a long exposure at night, as a picture or as a
// time-lapse. Flights, sky, land and weather are real; lamps of aircraft, the
// shapes of clouds and the lamps along roads are simulated. How the lamps of an
// aircraft flash and where they are depends on its type.
//
// Everything that gives light is added up in a picture with a large range, and
// then developed like a photo. A lamp leaves more light where it moves slowly,
// so a line is the power of the lamp times the time it spends on a pixel.
// Sizes are in pixels of a picture 1080 pixels high, so all sizes look the same.
//
// The sky keeps the brightness of a short exposure, however long the shutter is
// open: photographers do that too, by stacking many short ones.

import * as THREE from 'three';
import { Land, MOST_LAMPS, dice } from './night-land.js';
import * as sky from './night-sky.js';

const $ = id => document.getElementById(id);
const FOOT = 0.0003048;
const HOUR = 3600;
const NEAR_GROUND = 0.03;            // km
const WEATHER_STEP = 600;
const LOADING_WEATHER = 'Loading the weather…';
const MOON_STEPS = 400;
const STAR_STEP = 300;              // s of a star trail drawn as a straight line
const DEFAULTS = {
    shutter: 2 * HOUR, exposure: 0, glow: 1, stars: true, trails: true, moon: true, land: true, lamps: true, clouds: false, haze: true,
    shape: '16:9', photo: 2160, video: 1080, seconds: 15, fade: 'stay', credits: true
};

// --- Shaders ---------------------------------------------------------------

const COMMON = `
    precision highp float; precision highp int; precision highp sampler2D;
    uniform vec3 eye, sunAt, moonAt; uniform float moonlight, clouds, haze, townlight, close, open;
    uniform float glow[16]; uniform sampler2D weather; uniform vec2 weatherTimes; uniform int weatherCount;
    const float EARTH = 7433.;      // km, larger than it is because the air bends light

    float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
    float noise(vec2 p) {
        vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
        return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
    }
    float billow(vec2 p) {
        float sum = 0., size = .5;
        for (int i = 0; i < 5; i++) { sum += size * noise(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 17.; size *= .5; }
        return sum / .97;
    }
    /** Row 0: thickness of the haze, wind drift east and south, height of the haze. Then cover and base of clouds. */
    vec4 report(int row, float time) {
        float at = clamp((time - weatherTimes.x) / weatherTimes.y, 0., float(weatherCount - 1));
        int i = int(at), j = min(i + 1, weatherCount - 1);
        return mix(texelFetch(weather, ivec2(i, row), 0), texelFetch(weather, ivec2(j, row), 0), at - float(i));
    }
    /** Part of the light that comes through the clouds, over a distance in a direction; and how thick the clouds look. */
    vec2 cloudy(vec3 to, float far, float time) {
        if (clouds < .5) return vec2(1., 0.);
        vec2 drift = report(0, time).yz;
        float left = 1., thick = 0.;
        for (int i = 1; i < 4; i++) {
            vec2 layer = report(i, time).xy;
            if (layer.x < .02) continue;
            float up = layer.y - eye.y, path;
            if (up > 0.) path = EARTH * (-to.y + sqrt(to.y * to.y + 2. * up / EARTH));
            else if (to.y < -.0001) path = up / to.y;
            else continue;
            if (path > far || path > 400.) continue;
            vec2 at = (eye.xz + to.xz * path - drift) / (1.4 + layer.y * 1.1) + float(i) * 31.;
            float shape = billow(at + .0002 * time), edge = mix(.68, .2, layer.x);
            float one = exp(-6. * smoothstep(edge - .03, edge + .2, shape) - .25 * layer.x);
            thick += left * (1. - one) * smoothstep(edge, edge + .42, shape + .25 * (billow(at * 3.1) - .5));
            left *= one;
        }
        return vec2(left, thick);
    }
    float through(vec3 to, float far, float time) { return cloudy(to, far, time).x; }
    /** Part of the light that comes through the haze. */
    float clearness(float from, float to, float far, float time) {
        vec2 air = haze > .5 ? report(0, time).xw : vec2(.012, 1.2);
        float a = max(from, 0.) / air.y, b = max(to, 0.) / air.y;
        float thick = abs(b - a) < .01 ? exp(-a) : (exp(-a) - exp(-b)) / (b - a);
        return exp(-air.x * far * thick);
    }
    float clearSky(vec3 to, float time) {
        vec2 air = haze > .5 ? report(0, time).xw : vec2(.012, 1.2);
        return exp(-air.x * air.y * exp(-max(eye.y, 0.) / air.y) / (max(to.y, 0.) + .02));
    }
    float townGlow(vec3 to) {
        float at = mod(atan(to.x, -to.z) / 3.14159265 * 8. + 16., 16.);
        int i = int(at);
        return townlight * mix(glow[i % 16], glow[(i + 1) % 16], smoothstep(0., 1., at - float(i)));
    }
    float dusk() { float up = degrees(asin(clamp(sunAt.y, -1., 1.))); return pow(smoothstep(-18., -4., min(up, -5.)), 2.5); }
    /** Light of the sky without clouds. */
    vec3 skyLight(vec3 to) {
        float up = degrees(asin(clamp(to.y, 0., 1.)));
        float town = townGlow(to), day = dusk();
        vec3 light = vec3(.0055, .0065, .0125) + vec3(.012, .012, .02) * townlight;
        light += town * (vec3(.19, .085, .04) * exp(-up / 3.4) + vec3(.042, .027, .030) * exp(-up / 15.));
        float beside = .5 + .5 * dot(normalize(to.xz + 1e-6), normalize(sunAt.xz + 1e-6));
        light += day * (vec3(.10, .17, .36) * (.35 + .65 * beside) + vec3(1., .40, .13) * exp(-up / 7.) * beside * beside);
        float near = max(dot(to, moonAt), 0.);
        light += moonlight * (vec3(.028, .040, .068) + vec3(.10, .10, .11) * pow(near, 60.) + vec3(.25) * pow(near, 1500.));
        return light;
    }
    /** Light of haze and clouds that are lit from below. */
    vec3 cloudLight(vec3 to) {
        return vec3(.006, .0065, .008) + vec3(.15, .088, .052) * (.25 * townlight + townGlow(to)) * (.35 + .65 * exp(-max(to.y, 0.) * 3.))
            + dusk() * vec3(.16, .17, .24) + moonlight * vec3(.05, .055, .07);
    }`;

// Error function, for the light of a lamp that moved along a line, seen a little blurred
const BLUR = `
    const float SIGMA = .58;        // sharpness of the lens
    float erf(float x) { float y = 1. / (1. + .47047 * abs(x)); return sign(x) * (1. - y * (.3480242 + y * (-.0958798 + y * .7478556)) * exp(-x * x)); }
    float bell(float x) { return exp(-.5 * x * x / (SIGMA * SIGMA)) / (2.5066 * SIGMA); }
    /** 1 on a line of some length, and softly to 0 at its ends. */
    float along(float x, float length) { return .5 * (erf(x / (1.41421 * SIGMA)) - erf((x - length) / (1.41421 * SIGMA))); }`;

const LINE = `
    uniform vec2 size;              // of the picture, in pixels of a picture 1080 high
    flat varying float run; varying vec2 at;
    const float EDGE = 2.2;
    /** A thin rectangle from a to b, both in clip coordinates. */
    vec2 stroke(vec4 a, vec4 b) {
        vec2 from = a.xy / a.w * size * .5, step = b.xy / b.w * size * .5 - from;
        run = length(step);
        vec2 ahead = run > .0001 ? step / run : vec2(1., 0.);
        at = vec2(mix(-EDGE, run + EDGE, position.x), position.y * EDGE);
        return (from + ahead * at.x + vec2(-ahead.y, ahead.x) * at.y) / size * 2.;
    }`;

const ADDED = {
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor
};

// Lamps of one aircraft: on the body, at both wing tips and at the tail. From far
// away they are one line, and only the first is drawn.
const LAMPS_EACH = 4;

const TRACKS = {
    vertexShader: `${COMMON} ${LINE}
        uniform float fade, lens; uniform sampler2D types;
        attribute vec3 a, b, va, vb; attribute vec2 times, banks; attribute vec3 lamp;    // moments of both flashes, and type
        flat varying vec3 lightA, lightB; flat varying vec2 moments, depths, powers; flat varying vec4 rhythm; flat varying float rate, twice;

        vec3 place(vec3 p) { vec2 d = p.xz - eye.xz; p.y -= dot(d, d) / (2. * EARTH); return p; }
        vec3 rightOf(vec3 v, float bank) { return normalize(vec3(-v.z, 0., v.x) + 1e-9) * cos(bank) - vec3(0., sin(bank), 0.); }
        void main() {
            gl_Position = vec4(2., 2., 2., 1.);
            int which = gl_InstanceID % ${LAMPS_EACH}, row = int(lamp.z + .5);
            float t0 = max(times.x, open), t1 = min(times.y, close);
            if (t1 <= t0) return;
            vec4 size1 = texelFetch(types, ivec2(0, row), 0), flashing = texelFetch(types, ivec2(1, row), 0);
            vec4 kind = texelFetch(types, ivec2(2, row), 0);
            vec2 part = (vec2(t0, t1) - times.x) / (times.y - times.x);
            vec3 p = place(mix(a, b, part.x)), q = place(mix(a, b, part.y));
            vec3 v = normalize(mix(va, vb, part.x)), w = normalize(mix(va, vb, part.y));
            vec3 middle = (p + q) * .5 - eye;
            float far = length(middle), time = (t0 + t1) * .5;
            // Width of the aircraft in the picture
            bool apart = max(size1.x * 2., size1.y * .5) / max(far, .01) * projectionMatrix[1][1] * size.y * .5 > 1.;
            if (which > 0 && !apart) return;
            if (apart) {
                float reach = kind.w > .5 ? .0012 : size1.x, back = kind.w > .5 || which == 3 ? size1.y * .5 : size1.y * .08;
                float beside = which == 1 ? -reach : which == 2 ? reach : 0.;
                float over = which == 3 ? size1.z * .35 : 0.;
                if (which > 0) {
                    p += rightOf(v, mix(banks.x, banks.y, part.x)) * beside - v * back + vec3(0., over, 0.);
                    q += rightOf(w, mix(banks.x, banks.y, part.y)) * beside - w * back + vec3(0., over, 0.);
                }
            }
            vec4 from = projectionMatrix * viewMatrix * vec4(p, 1.), to = projectionMatrix * viewMatrix * vec4(q, 1.);
            const float near = .02;
            if (from.w < near || to.w < near) return;
            float power = lens * 648. / max(far * far, .01) * clearness(eye.y, eye.y + middle.y, far, time)
                * through(middle / far, far, time);
            if (fade > 0.) power *= exp((time - close) / fade);
            if (power * 12. < .002) return;
            moments = vec2(t0, t1); depths = vec2(from.w, to.w);
            vec3 toEye = -middle / far;
            vec3 warm = mix(vec3(1., .80, .56), vec3(.90, .95, 1.), kind.z);
            lightA = lightB = vec3(0.);
            bool all = !apart;
            for (int end = 0; end < 2; end++) {
                vec3 along = end == 0 ? v : w, spot = end == 0 ? p : q, to1 = normalize(eye - spot), light = vec3(0.);
                float ahead = dot(along, to1), side = dot(vec3(-along.z, 0., along.x), to1), front = max(ahead, 0.);
                float low = 1. / (1. + exp((spot.y - 3.05) / .12));        // landing lamps are on below 10,000 ft
                if (which == 0) light += warm * (kind.x * low * (.16 + 1.1 * front * front + 9. * pow(front, 30.)) + .1 * kind.y);
                // Red is seen from the left and green from the right, up to 110 degrees from ahead; behind that white
                if (ahead > -.34) {
                    if ((all || which == 1) && side < 0.) light += .16 * kind.y * vec3(1., .13, .06);
                    if ((all || which == 2) && side >= 0.) light += .16 * kind.y * vec3(.15, 1., .45);
                } else if (all || which == 3) light += .12 * kind.y * vec3(1., .9, .75);
                if (end == 0) lightA = light * power; else lightB = light * power;
            }
            // The wing tips flash to the front and the sides, the tail to the back
            float behind = flashing.w * (1. - smoothstep(-.6, -.4, dot(normalize(v + w), toEye)));
            float strobe = all ? 1. : which == 3 ? behind : which > 0 ? (1. - behind) * .5 : 0.;
            powers = power * vec2(.135 * flashing.y * strobe, which == 0 ? .12 * flashing.z : 0.);
            twice = size1.w > 1.5 && (which == 1 || which == 2 || behind < .5) ? 1. : 0.;
            bool together = texelFetch(types, ivec2(3, row), 0).x > .5;
            rhythm = vec4(flashing.x, lamp.x, together ? flashing.x : flashing.x * .93, together ? lamp.x - .5 : lamp.y);
            vec2 spot = stroke(from, to);
            rate = run / (t1 - t0);
            // Measured a little closer, because heights of the land are not that precise
            float w0 = mix(from.w, to.w, clamp(at.x / max(run, .001), 0., 1.));
            float bias = max(w0 - .03 - .004 * w0, w0 * .5);
            gl_Position = vec4(spot, clamp((-projectionMatrix[2][2] * bias + projectionMatrix[3][2]) / bias, -1., 1.), 1.);
        }`,
    fragmentShader: `${COMMON} ${BLUR}
        flat varying vec3 lightA, lightB; flat varying vec2 moments, depths, powers; flat varying vec4 rhythm; flat varying float rate, run, twice;
        varying vec2 at;
        /** Flashes as dots, or as an even line when they are too close together to see. */
        float dots(float time, float period, float phase) {
            float apart = period * rate, turn = fract(time / period + phase);
            return mix(1. / max(apart, .0001), bell(min(turn, 1. - turn) * apart), smoothstep(2., 5., apart));
        }
        void main() {
            float s = clamp(at.x / max(run, .0001), 0., 1.);
            float part = s * depths.x / mix(depths.y, depths.x, s);
            float time = mix(moments.x, moments.y, part), shown = along(at.x, run) * bell(at.y);
            // A lamp that does not seem to move leaves all its light in one place
            vec3 light = run > .02 ? mix(lightA, lightB, part) * shown / rate
                : mix(lightA, lightB, .5) * (moments.y - moments.x) * bell(at.x) * bell(at.y);
            if (run > .02) {
                // A double flash has its light in two parts, .11 s after each other
                float white = powers.x <= 0. ? 0. : twice > .5
                    ? .5 * (dots(time, rhythm.x, rhythm.y) + dots(time - .11, rhythm.x, rhythm.y)) : dots(time, rhythm.x, rhythm.y);
                float red = powers.y <= 0. ? 0. : dots(time, rhythm.z, rhythm.w);
                light += shown * (powers.x * white * vec3(.8, .9, 1.) + powers.y * red * vec3(1., .13, .06));
            }
            gl_FragColor = vec4(min(light, 60.), 1.);
        }`, ...ADDED
};

/** Lamps per type as a texture with a row for each. */
function typesTexture(profiles) {
    const data = new Float32Array(Math.max(1, profiles.length) * 16);
    profiles.forEach((each, i) => data.set([
        each.span / 2000, each.length / 1000, each.height / 1000, each.flashes,
        each.period, each.strobe, each.beacon, each.tail,
        each.landing, each.steady, Number(each.led), Number(each.rotor),
        Number(each.together), 0, 0, 0], 16 * i));
    const texture = new THREE.DataTexture(data, 4, Math.max(1, profiles.length), THREE.RGBAFormat, THREE.FloatType);
    texture.needsUpdate = true;
    return texture;
}

// Until the types are known, and for aircraft without a type
const SOME_AIRCRAFT = { span: 30, length: 30, height: 10, flashes: 1, period: 1.2, strobe: 1, beacon: 1, tail: 1,
    landing: 1, steady: 1, led: false, rotor: false, together: false };

const STARS = {
    vertexShader: `${COMMON} ${LINE}
        uniform float turned, lens, latitude; uniform int steps; uniform vec2 arc;     // degrees turned and seconds, for the whole trail
        attribute vec3 star; attribute vec4 shine;                       // direction; color and brightness
        flat varying vec3 light;
        vec3 direction(float turn) {
            float c = cos(radians(turn)), s = sin(radians(turn)), cl = cos(radians(latitude)), sl = sin(radians(latitude));
            float south = star.x * c + star.y * s, east = -star.x * s + star.y * c;
            return vec3(east, south * cl + star.z * sl, south * sl - star.z * cl);
        }
        void main() {
            gl_Position = vec4(2., 2., 2., 1.);
            int step = gl_InstanceID % steps;
            float one = 1. / float(steps), part = float(step) * one;
            vec3 p = direction(turned - arc.x * (1. - part)), q = direction(turned - arc.x * (1. - part - one));
            if (max(p.y, q.y) < -.06) return;
            vec4 from = projectionMatrix * vec4(mat3(viewMatrix) * p, 1.), to = projectionMatrix * vec4(mat3(viewMatrix) * q, 1.);
            if (from.w < .05 || to.w < .05) return;
            vec3 middle = normalize(p + q);
            float time = close - arc.y * (1. - part - .5 * one);
            light = shine.rgb * shine.w * lens * arc.y * one * clearSky(middle, time)
                * exp(-.2 / (max(middle.y, 0.) + .03)) * through(middle, 1000., time);
            gl_Position = vec4(stroke(from, to), .999999, 1.);
        }`,
    fragmentShader: `${COMMON} ${BLUR}
        flat varying vec3 light; flat varying float run; varying vec2 at;
        void main() {
            float shown = run > .05 ? along(at.x, run) / run : bell(at.x);
            gl_FragColor = vec4(min(light * shown * bell(at.y), 40.), 1.);
        }`, ...ADDED
};

const MOON = {
    vertexShader: `${COMMON}
        uniform float radius;
        attribute vec3 direction, light; attribute vec2 when;           // moment and strength
        varying vec2 at; flat varying vec3 to, right, over, shine; flat varying float power;
        void main() {
            to = normalize(direction); shine = light; at = position.xy * 1.15;
            right = normalize(cross(to, vec3(0., 1., 0.))); over = cross(right, to);
            power = when.y * clearSky(to, when.x) * exp(-.12 / (max(to.y, 0.) + .03)) * through(to, 1000., when.x);
            vec3 place = to + (right * at.x + over * at.y) * tan(radians(radius));
            vec4 spot = projectionMatrix * vec4(mat3(viewMatrix) * place, 1.);
            gl_Position = vec4(spot.xy, .999999 * spot.w, spot.w);
        }`,
    fragmentShader: `${COMMON}
        varying vec2 at; flat varying vec3 to, right, over, shine; flat varying float power;
        void main() {
            float r = length(at), soft = fwidth(r);
            float inside = 1. - smoothstep(1. - soft, 1. + soft, r);
            vec3 surface = right * at.x + over * at.y - to * sqrt(max(0., 1. - r * r));
            float lit = smoothstep(-.02, .3, dot(surface, shine)) + .012;
            float seas = 1. - .45 * smoothstep(.45, .68, billow(at * 1.6 + 5.));
            gl_FragColor = vec4(vec3(1., .95, .86) * lit * seas * inside * power, 1.);
        }`, ...ADDED
};

const LAMPS = {
    vertexShader: `${COMMON} ${LINE}
        uniform float lens; attribute vec4 place; attribute vec3 tint; flat varying vec3 light;
        void main() {
            gl_Position = vec4(2., 2., 2., 1.);
            vec3 p = place.xyz, d = p - eye;
            p.y -= dot(d.xz, d.xz) / (2. * EARTH);
            float far = max(length(d), .05);
            vec4 spot = projectionMatrix * viewMatrix * vec4(p, 1.);
            if (spot.w < .02) return;
            // Houses and trees hide lamps that are seen from low above the ground; those of the airport stand free
            float over = max((eye.y - p.y) / far, 0.);
            if (place.y >= 0. && tint.g < .99 && hash(place.xz * 91.7) > .06 + exp(-.0133 / (over + .0004))) return;
            light = tint * min(place.w * lens * 72. / (far * far), 30.) * clearness(eye.y, p.y, far, close) * through(d / far, far, close);
            if (max(light.r, light.g) < .002) return;
            at = position.xy; at.x = (position.x * 2. - 1.) * EDGE; at.y = position.y * EDGE; run = 0.;
            float bias = max(spot.w - .02 - .004 * spot.w, spot.w * .5);
            gl_Position = vec4(spot.xy / spot.w + at / size * 2.,
                clamp((-projectionMatrix[2][2] * bias + projectionMatrix[3][2]) / bias, -1., 1.), 1.);
        }`,
    fragmentShader: `${COMMON} ${BLUR}
        flat varying vec3 light; varying vec2 at;
        void main() { gl_FragColor = vec4(light * bell(at.x) * bell(at.y), 1.); }`, ...ADDED
};

const SKY = {
    uniforms: { toWorld: { value: new THREE.Matrix4() } },
    vertexShader: 'varying vec2 at; void main() { at = position.xy; gl_Position = vec4(position.xy, 1., 1.); }',
    fragmentShader: `${COMMON}
        uniform mat4 toWorld; varying vec2 at;
        void main() {
            vec4 end = toWorld * vec4(at, 1., 1.);
            vec3 to = normalize(end.xyz / end.w - eye);
            vec3 light = skyLight(to);
            float clear = clearSky(to, close);
            light = mix(cloudLight(to), light, mix(1., clear, .8));
            if (clouds > .5 && to.y > -.02) {
                // Clouds move while the shutter is open
                float span = min(close - open, 240.), shift = hash(gl_FragCoord.xy);
                vec2 seen = vec2(0.);
                for (int i = 0; i < 6; i++) seen += cloudy(to, 1000., close - span * (float(i) + shift) / 6.) / 6.;
                // Thin edges are bright and thick clouds dark, less so near the horizon
                light = mix(cloudLight(to) * mix(1., 1.75 - 1.5 * seen.y, smoothstep(0., .12, to.y)), light, seen.x);
            }
            if (to.y < 0.) light = mix(light, vec3(.003), smoothstep(0., -.03, to.y));
            gl_FragColor = vec4(light, 1.);
        }`,
    depthTest: false, depthWrite: false
};

const LAND = {
    vertex: `${COMMON}
        uniform sampler2D heights; uniform vec4 box; uniform float hilly, cells, sunk;
        varying vec2 spot; varying vec3 place, up;
        float height(vec2 part) { return texelFetch(heights, ivec2(clamp(part * cells, vec2(0.), vec2(cells - 1.))), 0).r; }
        void main() {
            vec2 part = vec2(position.x + .5, .5 - position.y);
            vec3 p = vec3(mix(box.x, box.z, part.x), 0., mix(box.y, box.w, part.y));
            up = vec3(0., 1., 0.);
            if (hilly > .5) {
                p.y = height(part);
                float one = 2. / cells, wide = 2. * one * (box.z - box.x);
                up = normalize(vec3(height(part - vec2(one, 0.)) - height(part + vec2(one, 0.)), wide,
                    height(part - vec2(0., one)) - height(part + vec2(0., one))));
            }
            spot = part;
            place = p;
            vec2 d = p.xz - eye.xz;
            p.y -= dot(d, d) / (2. * EARTH) + sunk;
            gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
        }`,
    fragment: `${COMMON}
        uniform sampler2D fields; uniform vec4 inner; uniform float painted;
        varying vec2 spot; varying vec3 place, up;
        void main() {
            if (place.x > inner.x + .1 && place.x < inner.z - .1 && place.z > inner.y + .1 && place.z < inner.w - .1) discard;
            vec3 color = painted > .5 ? texture2D(fields, spot).rgb * 1.6 : vec3(.07, .08, .06);
            vec3 normal = normalize(up), d = place - eye;
            float far = length(d);
            vec3 to = d / far;
            vec3 light = vec3(.05, .055, .075) + dusk() * vec3(.5, .6, .9) * (.5 + .5 * normal.y)
                + moonlight * vec3(.75, .85, 1.1) * max(dot(normal, moonAt), 0.) + townGlow(to) * vec3(.20, .12, .07);
            vec3 seen = color * light;
            float clear = clearness(eye.y, place.y, far, close);
            vec3 air = mix(cloudLight(to), skyLight(vec3(to.x, .01, to.z)), .5);
            gl_FragColor = vec4(mix(air * .8, seen, clear), 1.);
        }`
};

const FULL = 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const HALVE = `uniform sampler2D from; uniform vec2 step; varying vec2 at;
    void main() {
        vec3 sum = vec3(0.);
        for (int i = 0; i < 4; i++) sum += min(texture2D(from, at + (vec2(i % 2, i / 2) - .5) * step).rgb, 30.);
        gl_FragColor = vec4(sum * .25, 1.);
    }`;
const SOFTEN = `uniform sampler2D from; uniform vec2 step; varying vec2 at;
    void main() {
        vec3 sum = vec3(0.); float all = 0.;
        for (int i = -7; i <= 7; i++) { float w = exp(-float(i * i) / 12.5); sum += w * texture2D(from, at + float(i) * step).rgb; all += w; }
        gl_FragColor = vec4(sum / all, 1.);
    }`;
const DEVELOP = `precision highp float;
    uniform sampler2D from, near, wide; uniform float gain, glowing, seed; uniform vec2 grains; varying vec2 at;
    float hash(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
    void main() {
        vec3 light = texture2D(from, at).rgb + glowing * (.10 * texture2D(near, at).rgb + .12 * texture2D(wide, at).rgb);
        light = 1. - exp(-light * gain * 1.25);
        light = pow(clamp(light * 1.02 - .004, 0., 1.), vec3(1. / 1.75));
        vec3 spot = vec3(floor(at * grains), seed);
        light += (hash(spot) + hash(spot + 7.7) - 1.) * .016;
        gl_FragColor = vec4(light, 1.);
    }`;

// --- Weather ---------------------------------------------------------------

const COVERS = [[0.9, 'overcast'], [0.6, 'broken clouds'], [0.3, 'scattered clouds'], [0, 'a few clouds']];
const WEATHER_WORDS = { RA: 'rain', DZ: 'drizzle', SN: 'snow', FG: 'fog', BR: 'mist', HZ: 'haze', TS: 'thunderstorm', GR: 'hail', PL: 'ice pellets', SG: 'snow grains' };

/** Reports as a texture with a column for every ten minutes. */
function weatherTexture(reports, origin, until) {
    const count = Math.max(2, Math.ceil((until - origin) / WEATHER_STEP) + 1);
    const data = new Float32Array(count * 4 * 4);
    let drift = [0, 0], last = null;
    for (let i = 0; i < count; i++) {
        const report = reportAt(reports, origin + i * WEATHER_STEP);
        if (report) {
            const [from, knots] = report.wind, angle = (from ?? last ?? 240) * Math.PI / 180;
            last = from ?? last;
            const step = knots * 1.852 * 1.4 * WEATHER_STEP / HOUR;      // stronger up there than at the ground
            drift = [drift[0] - Math.sin(angle) * step, drift[1] + Math.cos(angle) * step];
        }
        const sight = report?.sight ?? 60;
        data.set([3 / sight, ...drift, sight < 2 ? 0.25 : 1.2], 4 * i);
        // The three layers that cover most
        const layers = [...(report?.clouds ?? [])].sort((a, b) => b[0] - a[0]).slice(0, 3).sort((a, b) => a[1] - b[1]);
        for (let row = 1; row < 4; row++) {
            const [cover, base] = layers[row - 1] ?? [0, (layers.at(-1)?.[1] ?? 1) + 0.5 * row];
            data.set([cover, Math.max(base, 0.03), 0, 0], 4 * (row * count + i));
        }
    }
    const texture = new THREE.DataTexture(data, count, 4, THREE.RGBAFormat, THREE.FloatType);
    texture.needsUpdate = true;
    return texture;
}

/** The report closest to a moment, within three hours. */
function reportAt(reports, time) {
    let best = null;
    for (const report of reports) {
        if (!best || Math.abs(report.time - time) < Math.abs(best.time - time)) best = report;
    }
    return best && Math.abs(best.time - time) < 3 * HOUR ? best : null;
}

function describeWeather(report) {
    if (!report) return 'No weather report.';
    const clouds = report.clouds.map(([cover, base]) =>
        `${COVERS.find(each => cover > each[0])[1]} at ${Math.round(base / FOOT / 100) * 100} ft`.replace(/(\d)(\d{3}) ft/, '$1,$2 ft'));
    const light = report.weather.startsWith('-') ? 'light ' : report.weather.startsWith('+') ? 'heavy ' : '';
    const words = Object.entries(WEATHER_WORDS).filter(([code]) => report.weather.includes(code))
        .map(([, word], i) => i ? word : light + word);
    const parts = [...words, ...(clouds.length ? clouds : ['no low clouds reported']),
        ...(report.sight ? [`${report.sight} km sight`] : [])].join(', ');
    return `${report.calculated ? 'Calculated weather: ' : ''}${report.calculated ? parts : parts[0].toUpperCase() + parts.slice(1)}.`;
}

// --- Flights ---------------------------------------------------------------

/** Smooth paths through the received points, in short pieces. */
function buildTracks(segments, shown, from, until, land, typeOf) {
    const pieces = [], { count, since } = segments;
    const random = dice(1);
    for (let first = 0; first < count;) {
        let last = first;
        while (last + 1 < count && segments.flight[last + 1] === segments.flight[first]
            && segments.times[2 * last + 2] === segments.times[2 * last + 1]) last++;
        const points = [];
        for (let i = first; i <= last + 1; i++) {
            const [array, k] = i > last ? [segments.to, last] : [segments.from, i];
            const side = i > last ? 2 * last + 1 : 2 * i;
            points.push([segments.times[side] + since, array[3 * k], segments.heights[side], array[3 * k + 2]]);
        }
        const wanted = shown(segments.kind[4 * first], segments.kind[4 * first + 1], segments.kind[4 * first + 3]);
        const path = points.filter((each, i) => !i || each[0] > points[i - 1][0]);
        const lamp = [random(), random(), typeOf(segments.flight[first])];
        if (wanted && path.length > 1 && path.at(-1)[0] > from && path[0][0] < until) addPath(pieces, path, lamp, from, land);
        first = last + 1;
    }
    return pieces;
}

function addPath(pieces, path, lamp, origin, land) {
    path.forEach(each => {
        // Heights are sent in steps of 25 ft and the pressure is not exact: on the runway that is some 20 m
        const ground = land(each[1], each[3]), above = Math.max(0, each[2] - ground);
        const close = above < NEAR_GROUND && Math.hypot(each[1], each[3]) < 5;
        each[2] = ground + Math.max(0.004, close ? above ** 3 / NEAR_GROUND ** 2 : above);
    });
    const slope = path.map((_, i) => {
        const between = (a, b, k) => (b[k] - a[k]) / (b[0] - a[0]);
        if (!i || i === path.length - 1) return [1, 2, 3].map(k => between(path[Math.max(i - 1, 0)], path[Math.max(i, 1)], k));
        const [a, p, b] = [path[i - 1], path[i], path[i + 1]];
        // The nearest point counts most
        return [1, 2, 3].map(k => ((b[0] - p[0]) * between(a, p, k) + (p[0] - a[0]) * between(p, b, k)) / (b[0] - a[0]));
    });
    const marks = [];
    for (let i = 0; i + 1 < path.length; i++) {
        const [p, q] = [path[i], path[i + 1]], length = q[0] - p[0];
        const turn = Math.abs(Math.atan2(slope[i][0] * slope[i + 1][2] - slope[i][2] * slope[i + 1][0],
            slope[i][0] * slope[i + 1][0] + slope[i][2] * slope[i + 1][2]));
        const steps = Math.min(40, Math.ceil(Math.max(length / 5, turn / 0.05)));
        const at = u => {
            const [u2, u3] = [u * u, u * u * u];
            return [1, 2, 3].map(k => (2 * u3 - 3 * u2 + 1) * p[k] + (u3 - 2 * u2 + u) * length * slope[i][k - 1]
                + (3 * u2 - 2 * u3) * q[k] + (u3 - u2) * length * slope[i + 1][k - 1]);
        };
        const speed = u => {
            const u2 = u * u;
            return [1, 2, 3].map(k => (6 * u2 - 6 * u) * (p[k] - q[k]) / length + (3 * u2 - 4 * u + 1) * slope[i][k - 1]
                + (3 * u2 - 2 * u) * slope[i + 1][k - 1] + 1e-9);
        };
        for (let n = i ? 1 : 0; n <= steps; n++) {
            const u = n / steps;
            marks.push({ time: p[0] + length * u - origin, at: at(u), moving: speed(u) });
        }
    }
    const banks = bankAngles(marks);
    for (let i = 1; i < marks.length; i++) {
        const [p, q] = [marks[i - 1], marks[i]];
        pieces.push(...p.at, ...q.at, ...p.moving, ...q.moving, p.time, q.time, ...lamp, banks[i - 1], banks[i]);
    }
}

/** How far the wings lean in a turn, in radians and to the right; from the speed and the turn. */
function bankAngles(marks) {
    const lean = marks.map((each, i) => {
        const [a, b] = [marks[Math.max(i - 1, 0)], marks[Math.min(i + 1, marks.length - 1)]];
        const turn = Math.atan2(a.moving[0] * b.moving[2] - a.moving[2] * b.moving[0], a.moving[0] * b.moving[0] + a.moving[2] * b.moving[2]);
        const speed = Math.hypot(each.moving[0], each.moving[2]);       // km/s
        return Math.min(0.6, Math.max(-0.6, Math.atan(speed * turn / Math.max(b.time - a.time, 0.5) / 0.00981)));
    });
    return lean.map((_, i) => {
        const near = lean.slice(Math.max(0, i - 2), i + 3);
        return near.reduce((sum, each) => sum + each, 0) / near.length;
    });
}

const PIECE = [['a', 3], ['b', 3], ['va', 3], ['vb', 3], ['times', 2], ['lamp', 3], ['banks', 2]];
const PIECE_SIZE = 19;

// --- The camera ------------------------------------------------------------

const QUAD = () => {
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    return geometry;
};

const starColor = index => {
    const warm = Math.min(1, Math.max(-0.3, index)) + 0.3;       // blue stars have a low number
    return [0.72 + 0.28 * Math.min(1, warm * 1.4), 0.82 + 0.1 * Math.min(1, warm) - 0.06 * warm, 1 - 0.42 * warm];
};
// Brightness of a star per second; less different than in reality, as the eye sees them
const starPower = magnitude => 0.13 * 10 ** (-0.31 * magnitude);

/**
 * host: renderer, code of the airport, segments(), shown(runway, type, hold), view() with the camera and
 * { up } when standing, moment(), stamp(time), draw(), resize().
 */
export class Night {
    constructor(host) {
        this.host = host;
        this.settings = { ...DEFAULTS, ...JSON.parse(localStorage.getItem('airport-night') || '{}') };
        this.active = this.busy = false;
        this.camera = new THREE.PerspectiveCamera(50, 1, 0.004, 500);
        const shared = {
            eye: new THREE.Vector3(), sunAt: new THREE.Vector3(0, -1, 0), moonAt: new THREE.Vector3(0, -1, 0), moonlight: 0,
            clouds: 0, haze: 0, townlight: 0, close: 0, open: 0, glow: Array(16).fill(0), weather: weatherTexture([], 0, 0),
            weatherTimes: new THREE.Vector2(0, WEATHER_STEP), weatherCount: 2, size: new THREE.Vector2(), lens: 1, fade: 0,
            turned: 0, latitude: 0, types: typesTexture([SOME_AIRCRAFT]),
            steps: 1, arc: new THREE.Vector2(), radius: 0.26
        };
        this.uniforms = Object.fromEntries(Object.entries(shared).map(([name, value]) => [name, { value }]));
        const mesh = (settings, geometry) => {
            const made = new THREE.Mesh(geometry, new THREE.ShaderMaterial({ ...settings, uniforms: { ...this.uniforms, ...settings.uniforms } }));
            made.frustumCulled = false;
            return made;
        };
        this.sky = mesh(SKY, new THREE.PlaneGeometry(2, 2));
        this.sky.renderOrder = -10;
        this.tracks = mesh(TRACKS, QUAD());
        this.stars = mesh(STARS, QUAD());
        this.lamps = mesh(LAMPS, QUAD());
        const disc = QUAD();
        disc.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
        [['direction', 3], ['light', 3], ['when', 2]].forEach(([name, size]) =>
            disc.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array((MOON_STEPS + 1) * size), size)));
        this.moon = mesh(MOON, disc);
        this.scene = new THREE.Scene();
        this.scene.add(this.sky, this.tracks, this.stars, this.lamps, this.moon);
        [this.tracks, this.stars, this.lamps, this.moon].forEach((each, i) => { each.renderOrder = 10 + i; each.visible = false; });

        this.flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
        const pass = (fragmentShader, uniforms) => new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
            uniforms: Object.fromEntries(Object.entries(uniforms).map(([name, value]) => [name, { value }])),
            vertexShader: FULL, fragmentShader, depthTest: false, depthWrite: false
        }));
        this.halve = pass(HALVE, { from: null, step: new THREE.Vector2() });
        this.soften = pass(SOFTEN, { from: null, step: new THREE.Vector2() });
        this.develop = pass(DEVELOP, { from: null, near: null, wide: null, gain: 1, glowing: 1, seed: 0, grains: new THREE.Vector2() });
        this.targets = null;
        this.reports = [];
        this.types = {};                                // icao -> type
        this.typeRows = new Map();                      // type -> row in the texture
        this.tracksFor = '';
        this.bind();
    }

    // --- What is in the picture ---

    /** Everything that depends on the airport, once it is known. */
    begin(airport) {
        this.airport = airport;
        this.uniforms.latitude.value = airport.place[0];
        this.land = new Land(airport, { vertex: LAND.vertex, fragment: LAND.fragment, uniforms: this.uniforms }, () => {
            this.tracksFor = '';
            this.status();
            this.host.draw();
        });
        this.scene.add(this.land.meshes);
    }

    async loadStars() {
        this.catalog ??= fetch('night-stars.json').then(response => response.json()).then(({ stars }) => {
            this.starList = stars;
            this.host.draw();
        }).catch(error => { console.error(error); this.catalog = null; });
    }

    async loadWeather(from, until) {
        const wanted = `${Math.floor(from / 86400)} ${Math.floor(until / 86400)}`;
        if (this.weatherFor === wanted) return this.weatherLoading;
        this.weatherFor = wanted;
        this.weatherProblem = LOADING_WEATHER;
        return this.weatherLoading = (async () => {
            try {
                const response = await fetch(`/api/adsb/weather?${new URLSearchParams({
                    airport: this.host.code, since: Math.floor(from / 86400) * 86400 + 1, until: Math.floor(until / 86400 + 1) * 86400 - 1 })}`);
                if (!response.ok) throw new Error(response.status);
                this.reports = (await response.json()).reports;
                this.weatherProblem = '';
            } catch (error) {
                console.error(error);
                this.reports = [];
                this.weatherProblem = 'The weather reports could not be loaded yet.';
                setTimeout(() => {
                    if (this.weatherFor !== wanted || this.busy) return;
                    this.weatherFor = this.tracksFor = '';
                    this.host.draw();
                }, 30000);
            }
            this.tracksFor = '';
            this.status();
            this.host.draw();
        })();
    }

    /** Which lamps the aircraft have, by their type. */
    async loadTypes(segments) {
        const flying = [...new Set(segments.flight.subarray(0, segments.count))].map(this.host.icao);
        const unknown = [...new Set(flying)].filter(icao => !(icao in this.types));
        if (!unknown.length) return;
        this.typesLoading = true;
        try {
            const response = await fetch('/api/adsb/lights', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ icao: unknown }) });
            if (!response.ok) throw new Error(response.status);
            const { types, profiles } = await response.json();
            Object.assign(this.types, types);
            this.profiles = { ...this.profiles, ...profiles };
            const known = Object.keys(this.profiles);
            this.typeRows = new Map(known.map((type, i) => [type, i + 1]));
            this.uniforms.types.value.dispose();
            this.uniforms.types.value = typesTexture([SOME_AIRCRAFT, ...known.map(type => this.profiles[type])]);
            this.tracksFor = '';
        } catch (error) {
            console.error(error);           // all aircraft then have the same lamps
        } finally {
            this.typesLoading = false;
            this.host.draw();
        }
    }

    /** Flights and weather around the time the shutter is open. */
    prepare(open, close) {
        const segments = this.host.segments();
        const filter = this.host.filter();
        const covered = this.origin <= open && this.until >= close;
        const key = `${filter} ${this.settings.land}`;
        if (covered && this.segments === segments && this.tracksFor === key) return;
        if (this.segments !== segments) this.loadTypes(segments);
        this.segments = segments;
        this.tracksFor = key;
        this.origin = open - 2 * HOUR;
        this.until = close + 4 * HOUR;
        this.loadWeather(this.origin, this.until);
        const pieces = new Float32Array(buildTracks(segments, this.host.shown, this.origin, this.until, (x, z) => this.land.height(x, z),
            flight => this.typeRows.get(this.types[this.host.icao(flight)]) ?? 0));
        const geometry = QUAD(), buffer = new THREE.InstancedInterleavedBuffer(pieces.length ? pieces : new Float32Array(PIECE_SIZE), PIECE_SIZE, LAMPS_EACH);
        PIECE.reduce((offset, [name, size]) => {
            geometry.setAttribute(name, new THREE.InterleavedBufferAttribute(buffer, size, offset));
            return offset + size;
        }, 0);
        geometry.instanceCount = pieces.length / PIECE_SIZE * LAMPS_EACH;
        this.tracks.geometry.dispose();
        this.tracks.geometry = geometry;
        this.tracks.visible = geometry.instanceCount > 0;
        this.uniforms.weather.value.dispose();
        const texture = this.uniforms.weather.value = weatherTexture(this.reports, this.origin, this.until);
        this.uniforms.weatherCount.value = texture.image.width;
        this.uniforms.weatherTimes.value.set(0, WEATHER_STEP);
    }

    placeStars(open, close) {
        const { stars, trails } = this.settings;
        this.stars.visible = Boolean(stars && this.starList);
        if (!this.stars.visible) return;
        const seconds = trails ? Math.max(close - open, 30) : 30;
        const steps = trails ? Math.max(1, Math.ceil(seconds / STAR_STEP)) : 1;
        const day = Math.floor(close / (2 * HOUR));
        if (this.starsFor !== `${day} ${steps}`) {
            this.starsFor = `${day} ${steps}`;
            const turn = sky.precession(close);
            const all = [...this.starList.map(([ra, dec, magnitude, color]) => [turn(sky.fromDegrees(ra, dec)), magnitude, starColor(color)]),
                ...sky.planets(close).map(({ at, magnitude, name }) => [at, magnitude, name === 'Mars' ? [1, 0.6, 0.4] : [1, 0.95, 0.85]])];
            const geometry = QUAD();
            geometry.setAttribute('star', new THREE.InstancedBufferAttribute(new Float32Array(all.flatMap(each => each[0])), 3, false, steps));
            geometry.setAttribute('shine', new THREE.InstancedBufferAttribute(
                new Float32Array(all.flatMap(([, magnitude, color]) => [...color, starPower(magnitude)])), 4, false, steps));
            geometry.instanceCount = all.length * steps;
            this.stars.geometry.dispose();
            this.stars.geometry = geometry;
        }
        this.uniforms.turned.value = sky.siderealTime(close, this.airport.place[1]);
        this.uniforms.arc.value.set(seconds * 360.9856 / 86400, seconds);
        this.uniforms.steps.value = steps;
    }

    placeMoonAndSun(open, close) {
        const [lat, lon] = this.airport.place, { moon, trails } = this.settings;
        this.uniforms.sunAt.value.set(...sky.toLocal(sky.sun(close).at, close, lat, lon));
        const now = sky.moonFrom(close, lat, lon);
        const high = sky.altitude(now.direction);
        this.uniforms.moonAt.value.set(...now.direction);
        this.uniforms.moonlight.value = moon ? now.lit ** 1.7 * Math.min(1, Math.max(0, (high + 1) / 25)) : 0;
        this.uniforms.radius.value = now.radius;
        this.moon.visible = moon;
        if (!moon) return;
        const { direction, light, when } = this.moon.geometry.attributes;
        const span = trails ? close - open : 0, steps = Math.min(MOON_STEPS, Math.floor(span / 20));
        const put = (i, time, each, power) => {
            direction.setXYZ(i, ...each.direction);
            light.setXYZ(i, ...each.light);
            when.setXY(i, time - this.origin, power);
        };
        put(0, close, now, 1.5);
        for (let i = 1; i <= steps; i++) {
            const time = close - span * i / steps;
            // It moves its own width in about two minutes
            put(i, time, sky.moonFrom(time, lat, lon), 0.9 * Math.min(1, span / steps / 125));
        }
        [direction, light, when].forEach(each => { each.needsUpdate = true; });
        this.moon.geometry.instanceCount = steps + 1;
    }

    placeLamps() {
        this.lamps.visible = this.settings.lamps && Boolean(this.land.lampData?.place.length);
        this.uniforms.townlight.value = Number(this.settings.lamps);
        this.uniforms.glow.value = this.land.glow;
        if (!this.land.lampsChanged) return;
        this.land.lampsChanged = false;
        const { place, color } = this.land.lampData, geometry = QUAD();
        geometry.setAttribute('place', new THREE.InstancedBufferAttribute(place, 4));
        geometry.setAttribute('tint', new THREE.InstancedBufferAttribute(color, 3));
        geometry.instanceCount = Math.min(place.length / 4, MOST_LAMPS);
        this.lamps.geometry.dispose();
        this.lamps.geometry = geometry;
    }

    // --- Taking the picture ---

    /** Part of the window that is in the photo, in pixels of the page. */
    frame() {
        const [across, down] = this.settings.shape.split(':').map(Number), shape = across / down;
        const height = Math.min(innerHeight, innerWidth / shape);
        return { width: height * shape, height, shape };
    }

    useTargets(width, height, samples) {
        if (this.targets?.width === width && this.targets.height === height) return this.targets;
        this.targets?.all.forEach(each => each.dispose());
        const target = (w, h, options = {}) => new THREE.WebGLRenderTarget(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)),
            { type: THREE.HalfFloatType, depthBuffer: false, ...options });
        const main = target(width, height, { depthBuffer: true, samples });
        const halves = [];
        for (let [w, h] = [width / 2, height / 2]; ; w /= 2, h /= 2) {
            halves.push(target(w, h));
            if (h <= 90) break;
        }
        const near = Math.max(0, halves.findIndex(each => each.height <= 300)), wide = halves.length - 1;
        const spare = [near, wide].map(i => target(halves[i].width, halves[i].height));
        const soft = [near, wide].map(i => target(halves[i].width, halves[i].height));
        return this.targets = { width, height, main, halves, near, wide, spare, soft, all: [main, ...halves, ...spare, ...soft] };
    }

    pass(mesh, target) {
        this.host.renderer.setRenderTarget(target);
        this.host.renderer.render(mesh, this.flat);
    }

    /** view: { position, quaternion, fov, up when standing }; fov of the photo, not of the window. */
    expose(view, open, close, { width, height, fullFov, samples = 0, seed = 0, unit = height / 1080 }) {
        const { renderer } = this.host, { uniforms, camera, settings } = this;
        this.land.update(view.position.x, view.position.z, settings.land, settings.lamps);
        this.prepare(open, close);
        this.placeStars(open, close);
        this.placeMoonAndSun(open, close);
        this.placeLamps();
        const ground = this.land.height(view.position.x, view.position.z);
        camera.position.copy(view.position);
        camera.position.y = view.up === undefined ? Math.max(view.position.y, ground + 0.01) : ground + view.up;
        camera.quaternion.copy(view.quaternion);
        camera.fov = fullFov ?? view.fov;
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        camera.updateMatrixWorld();
        uniforms.eye.value.copy(camera.position);
        uniforms.close.value = close - this.origin;
        uniforms.open.value = open - this.origin;
        uniforms.fade.value = settings.fade === 'stay' ? 0 : Math.max(60, (close - open) * 0.12, settings.shutter * 0.08);
        uniforms.clouds.value = Number(settings.clouds && this.reports.length > 0);
        uniforms.haze.value = Number(settings.haze && this.reports.length > 0);
        uniforms.size.value.set(width / unit, height / unit);
        // A longer lens has a larger opening, and so gathers more light
        uniforms.lens.value = Math.min(6, (540 / Math.tan(view.fov * Math.PI / 360) / 1000) ** 1.3);
        this.sky.material.uniforms.toWorld.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);

        const targets = this.useTargets(width, height, samples);
        renderer.setRenderTarget(targets.main);
        renderer.setClearColor(0, 1);
        renderer.clear();
        renderer.render(this.scene, camera);
        let from = targets.main;
        targets.halves.forEach(half => {
            this.halve.material.uniforms.from.value = from.texture;
            this.halve.material.uniforms.step.value.set(1 / from.width, 1 / from.height);
            this.pass(this.halve, half);
            from = half;
        });
        [targets.near, targets.wide].forEach((i, k) => {
            const { from: source, step } = this.soften.material.uniforms, { width: w, height: h } = targets.halves[i];
            source.value = targets.halves[i].texture;
            step.value.set(1 / w, 0);
            this.pass(this.soften, targets.spare[k]);
            source.value = targets.spare[k].texture;
            step.value.set(0, 1 / h);
            this.pass(this.soften, targets.soft[k]);
        });
        const develop = this.develop.material.uniforms;
        develop.from.value = targets.main.texture;
        develop.near.value = targets.soft[0].texture;
        develop.wide.value = targets.soft[1].texture;
        develop.gain.value = 2 ** settings.exposure;
        develop.glowing.value = settings.glow;
        develop.seed.value = seed % 977;
        develop.grains.value.set(width / unit, height / unit);
        this.pass(this.develop, null);
    }

    shutterTimes() {
        const close = this.host.moment();
        return [close - this.settings.shutter, close];
    }

    photoFov(view) {
        return 2 * Math.atan(Math.tan(view.fov * Math.PI / 360) * this.frame().height / innerHeight) * 180 / Math.PI;
    }

    /** The picture in the window. */
    show() {
        if (!this.airport) return;
        const view = this.host.view(), size = this.host.renderer.getDrawingBufferSize(new THREE.Vector2());
        this.expose({ ...view, fov: this.photoFov(view) }, ...this.shutterTimes(), {
            width: size.x, height: size.y, fullFov: view.fov, samples: 4, unit: this.frame().height * size.y / innerHeight / 1080 });
        this.status();
    }

    /** A canvas with a photo of the chosen shape. */
    take(view, open, close, lines, seed = 0) {
        const { shape } = this.frame();
        const even = value => 2 * Math.round(value / 2);
        // lines is the short side
        const [width, height] = shape >= 1 ? [even(lines * shape), lines] : [lines, even(lines / shape)];
        const { renderer } = this.host;
        if (Math.max(width, height) > renderer.capabilities.maxTextureSize) throw new Error('This computer cannot make a picture that large.');
        const size = renderer.getDrawingBufferSize(new THREE.Vector2());
        if (size.x !== width || size.y !== height) {
            renderer.setPixelRatio(1);
            renderer.setSize(width, height, false);
        }
        this.expose(view, open, close, { width, height, samples: lines <= 2160 ? 4 : 0, seed });
        if (this.paper?.width !== width || this.paper.height !== height) {
            this.paper = document.createElement('canvas');
            [this.paper.width, this.paper.height] = [width, height];
        }
        const context = this.paper.getContext('2d');
        context.drawImage(renderer.domElement, 0, 0);
        if (this.settings.credits) {
            context.font = `${Math.round(lines / 90)}px system-ui, sans-serif`;
            context.fillStyle = '#ffffff70';
            context.textAlign = 'right';
            context.fillText(this.credit(), width - lines / 70, height - lines / 70);
        }
        return this.paper;
    }

    credit() {
        const { settings } = this;
        return ['Flights: adsb.lol, adsb.fi',
            settings.land ? 'Land: Mapzen, EOxCloudless 2016 (modified Copernicus data)' : '',
            settings.lamps ? 'Lamps: © OpenStreetMap, OpenMapTiles, NASA' : ''].filter(Boolean).join(' · ');
    }

    /** Wait until the land, lamps, stars and weather for a view are there. */
    async ready(view, open, close) {
        await this.loadStars();
        await this.catalog;
        this.land.failed = false;
        for (let i = 0; i < 600 && !this.cancelled; i++) {
            this.land.update(view.position.x, view.position.z, this.settings.land, this.settings.lamps);
            this.prepare(open, close);
            const waiting = (this.settings.clouds || this.settings.haze) && this.weatherProblem === LOADING_WEATHER && i < 250;
            if (!this.land.busy && !waiting && !this.typesLoading) return;
            await new Promise(done => setTimeout(done, 100));
        }
    }

    currentView() {
        const view = this.host.view();
        return { position: view.position.clone(), quaternion: view.quaternion.clone(), fov: this.photoFov(view), up: view.up };
    }

    fileName(ending) {
        const when = new Date(this.host.moment() * 1000);
        const two = value => String(value).padStart(2, '0');
        return `night-${this.host.code}-${when.getFullYear()}-${two(when.getMonth() + 1)}-${two(when.getDate())}-${two(when.getHours())}${two(when.getMinutes())}${ending}`;
    }

    download(address, name) {
        Object.assign(document.createElement('a'), { href: address, download: name }).click();
    }

    async work(task) {
        if (this.busy) return;
        this.busy = true;
        this.cancelled = false;
        this.showBusy();
        try {
            await task();
        } catch (error) {
            console.error(error);
            this.say(error.message || 'That did not work.');
        } finally {
            this.busy = false;
            this.paper = null;
            this.showBusy();
            this.host.resize();
        }
    }

    savePhoto() {
        return this.work(async () => {
            const view = this.currentView(), times = this.shutterTimes();
            this.say('Loading land and sky…');
            await this.ready(view, ...times);
            this.say('Taking the photo…');
            await new Promise(done => setTimeout(done, 30));
            const paper = this.take(view, ...times, this.settings.photo);
            const blob = await new Promise(done => paper.toBlob(done, 'image/png'));
            if (!blob) throw new Error('This computer cannot make a picture that large.');
            const address = URL.createObjectURL(blob);
            this.download(address, this.fileName(`-${this.settings.photo}.png`));
            setTimeout(() => URL.revokeObjectURL(address), 60000);
            this.say(`Photo saved: ${paper.width} × ${paper.height}, ${(blob.size / 1e6).toFixed(1)} MB.`);
        });
    }

    /** From the start view to the view now, with a soft start and end. */
    viewAt(part, last) {
        const first = this.startView;
        if (!first) return last;
        const s = part * part * (3 - 2 * part);
        // Heights above the ground can only be mixed when both are; the land is added later
        const upright = first.up !== undefined && last.up !== undefined;
        const standing = each => each.up === undefined ? each.position : each.position.clone().setY(
            this.land.height(each.position.x, each.position.z) + each.up);
        return {
            position: standing(first).clone().lerp(standing(last), s), quaternion: first.quaternion.clone().slerp(last.quaternion, s),
            fov: first.fov * (last.fov / first.fov) ** s, up: upright ? first.up + (last.up - first.up) * s : undefined
        };
    }

    saveVideo() {
        return this.work(async () => {
            const last = this.currentView(), [open, close] = this.shutterTimes(), { video: lines, seconds } = this.settings;
            const fps = 30, count = seconds * fps, hold = this.startView ? 0 : fps;        // the finished picture stays for a second
            const api = async (path, options) => {
                const response = await fetch(`/api/adsb/videos${path}`, options);
                if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'The receiver computer does not answer.');
                return response.json();
            };
            this.say('Loading land and sky…');
            for (const part of this.startView ? [0, 1] : [1]) await this.ready(this.viewAt(part, last), open, close);
            const jpeg = paper => new Promise(done => paper.toBlob(done, 'image/jpeg', 0.96));
            let id = null;
            const began = performance.now();
            try {
                let sending = Promise.resolve(), blob = null;
                for (let i = 0; i < count + hold; i++) {
                    if (this.cancelled) throw new Error('The video was cancelled.');
                    if (i < count) {
                        const part = (i + 1) / count, now = open + (close - open) * part;
                        const view = this.viewAt(part, last);
                        if (this.startView) await this.ready(view, open, close);
                        const paper = this.take(view, open, now, lines, i);
                        blob = await jpeg(paper);
                        id ??= (await api('', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ width: paper.width, height: paper.height, fps, title: this.fileName('') }) })).id;
                    }
                    await sending;
                    const picture = blob;
                    sending = api(`/${id}/${i}`, { method: 'PUT', body: picture, headers: { 'Content-Type': 'image/jpeg' } });
                    sending.catch(() => {});
                    const left = (performance.now() - began) / (i + 1) * (count + hold - i - 1) / 1000;
                    this.say(`Making the video: ${Math.floor((i + 1) / (count + hold) * 100)}%, ${left > 90 ? `${Math.round(left / 60)} min` : `${Math.ceil(left)} s`} left`);
                }
                await sending;
                this.say('Finishing the video…');
                const made = await api(`/${id}/finish`, { method: 'POST' });
                id = null;
                this.download(`/api/adsb/videos/${made.name}`, made.name);
                this.say(`Video saved: ${made.name}, ${(made.bytes / 1e6).toFixed(1)} MB.`);
            } finally {
                if (id) await api(`/${id}`, { method: 'DELETE' }).catch(() => {});
            }
        });
    }

    // --- Panel ---

    say(text) { $('night-progress').textContent = text; }

    showBusy() {
        document.querySelectorAll('#night button, #night input, #night select').forEach(each => { each.disabled = this.busy; });
        $('night-cancel').hidden = !this.busy;
        $('night-cancel').disabled = false;
        $('night-start').textContent = this.startView ? 'Forget the start view' : 'Start from this view';
    }

    showFrame() {
        const { width, height } = this.frame();
        Object.assign($('night-frame').style, { width: `${width}px`, height: `${height}px` });
    }

    /** What the sky and weather are at the moment the shutter closes. */
    status() {
        if (!this.airport || !this.active) return;
        const [open, close] = this.shutterTimes(), [lat, lon] = this.airport.place;
        const moon = sky.moonFrom(close, lat, lon), high = sky.altitude(moon.direction);
        const sunHigh = sky.altitude(sky.toLocal(sky.sun(close).at, close, lat, lon));
        const wind = ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'];
        const text = [
            `Open from ${this.host.stamp(open)} to ${this.host.stamp(close)}.`,
            sunHigh > -5 ? 'The sun is up or has just set then; the photo shows dusk.' : '',
            `Moon ${Math.round(moon.lit * 100)}% lit, ${high > 0 ? `${Math.round(high)}° high in the ${wind[Math.round(sky.bearing(moon.direction) / 45) % 8]}` : 'below the horizon'}.`,
            this.weatherProblem || describeWeather(reportAt(this.reports, close)),
            this.land.busy ? 'Loading the land…' : this.land.failed ? 'Part of the land could not be loaded.' : ''
        ].filter(Boolean).join(' ');
        if ($('night-status').textContent !== text) $('night-status').textContent = text;
    }

    apply() {
        const { settings } = this;
        document.querySelectorAll('[data-night]').forEach(input => {
            if (input.type === 'checkbox') input.checked = settings[input.dataset.night];
            else input.value = settings[input.dataset.night];
        });
        $('night-trails').hidden = !settings.stars && !settings.moon;
        localStorage.setItem('airport-night', JSON.stringify(settings));
        this.showFrame();
        this.status();
        this.host.draw();
    }

    toggle(on) {
        this.active = on;
        document.body.classList.toggle('night', on);
        $('night').hidden = $('night-frame').hidden = !on;
        $('night-open').setAttribute('aria-pressed', on);
        if (on) {
            this.loadStars();
            this.apply();
            this.showBusy();
        } else {
            this.targets?.all.forEach(each => each.dispose());
            this.targets = null;
        }
    }

    bind() {
        document.querySelectorAll('[data-night]').forEach(input => {
            input.oninput = () => {
                this.settings[input.dataset.night] = input.type === 'checkbox' ? input.checked
                    : typeof DEFAULTS[input.dataset.night] === 'number' ? Number(input.value) : input.value;
                this.apply();
            };
        });
        $('night-photo').onclick = () => this.savePhoto();
        $('night-video').onclick = () => this.saveVideo();
        $('night-cancel').onclick = () => { this.cancelled = true; };
        $('night-start').onclick = () => {
            this.startView = this.startView ? null : this.currentView();
            this.say(this.startView ? 'Now move to where the camera must end.' : '');
            this.showBusy();
        };
        addEventListener('resize', () => this.showFrame());
    }
}
