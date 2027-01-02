// Clips of the flights with a moving camera, to watch and to turn into a video.
// The camera follows a path that is worked out, like a circle, or the way the
// user moved it in a recording. The pictures of the video are drawn one by one,
// so the video is smooth and sharp even when the page was not.

import { frameIn, makeVideo, pictureSize, videoLines } from './video-maker.js';

const $ = id => document.getElementById(id);
const RATE = 30;                    // poses per second in a recording
const LONGEST = 300;                // s
const KEPT = 'airport-clip';
const USUAL_FOV = 25;               // degrees, in the height of the video
const PLAY_SECONDS = 60;            // for the whole period at speed 1, as on the page
const AIRPORT = [0, 2, 0];          // km, what the camera looks at
const DEFAULTS = { path: 'circle', shape: '16:9', lines: 1080, fps: 60, steady: 0.3, flights: 'play', title: true, labels: false, bearing: 205 };
// Degrees to turn, seconds, direction, and where the camera begins and ends: degrees above the horizon and km from the middle
const PATHS = {
    circle: { turn: 360, seconds: 30, way: 1, above: 28, far: 150 },
    wave: { turn: 360, seconds: 30, way: 1, above: 10, far: 130, above2: 50, far2: 170 },
    spiral: { turn: 720, seconds: 45, way: 1, above: 6, far: 60, above2: 65, far2: 190 },
    swing: { turn: 180, seconds: 30, way: 1, above: 15, far: 130, above2: 35, far2: 130 },
    runway: { seconds: 20, above: 24, far: 110, above2: 9, far2: 14 }
};
const RECORDED = 'recorded';
// A pose is [part of the period, speed, take, standing, field of view, ...six numbers for the place of the camera].
// The camera jumps when another take starts.
const TAKE = 2, FIRST_SMOOTH = 4;

const soft = part => part * part * (3 - 2 * part);

/**
 * Where the camera is on a path, for part 0 to 1: bearing from the middle in degrees, degrees above the horizon and km.
 * Circle, wave and swing end where they began.
 */
function along(path, { turn = 0, way = 1, above, far, above2 = above, far2 = far }, bearing, part) {
    const wave = turns => (1 - Math.cos(2 * Math.PI * turns * part)) / 2;
    const [turned, risen] = {
        circle: () => [part, 0],
        wave: () => [part, wave(Math.max(1, Math.round(turn / 360)))],
        spiral: () => [part, soft(part)],
        swing: () => [wave(1), wave(1)],
        runway: () => [0, soft(part)]
    }[path]();
    return { bearing: bearing + way * turn * turned, above: above + (above2 - above) * risen, far: far * (far2 / far) ** risen };
}

const mix = (a, b, part) => a[TAKE] === b[TAKE] ? a.map((value, i) => value + (b[i] - value) * part) : part < 0.5 ? a : b;

/** Poses at equal steps, from poses at the moments the page was drawn. */
function regular(times, poses) {
    let i = 0;
    return Array.from({ length: Math.floor(times.at(-1) * RATE) + 1 }, (_, k) => {
        const time = k / RATE;
        while (i < times.length - 2 && times[i + 1] < time) i++;
        const part = (time - times[i]) / (times[i + 1] - times[i]);
        return mix(poses[i], poses[i + 1], Math.min(1, Math.max(0, part))).map(value => Number(value.toFixed(5)));
    });
}

/** The same movement without the shaking of a hand; seconds is how far the average reaches. */
function steadied(poses, seconds) {
    if (!seconds) return poses;
    const sigma = seconds * RATE, reach = Math.ceil(3 * sigma);
    const weights = Array.from({ length: reach + 1 }, (_, i) => Math.exp(-0.5 * (i / sigma) ** 2));
    return poses.map((pose, i) => {
        const sum = Array(pose.length).fill(0);
        // As far back as forward, so that the start and the end stay where they are
        let room = 0, total = 0;
        while (room < reach && poses[i - room - 1]?.[TAKE] === pose[TAKE] && poses[i + room + 1]?.[TAKE] === pose[TAKE]) room++;
        for (let k = -room; k <= room; k++) {
            const weight = weights[Math.abs(k)];
            total += weight;
            for (let n = FIRST_SMOOTH; n < pose.length; n++) sum[n] += weight * poses[i + k][n];
        }
        return pose.map((value, n) => n < FIRST_SMOOTH ? value : sum[n] / total);
    });
}

const length = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

export class Clip {
    /**
     * host: { code, ready(), pose(), place(pose, scale), look(pose), orbit(), runway(), play(), pause(), hold(on, before),
     *         take({ width, height, unit, lines, seed, title, labels }), nightShape(), period(), resize(), draw() }
     */
    constructor(host) {
        this.host = host;
        const kept = JSON.parse(localStorage.getItem('airport-clip-settings') || '{}');
        this.settings = { ...DEFAULTS, ...kept };
        this.settings.paths = Object.fromEntries(Object.entries(PATHS).map(([name, path]) => [name, { ...path, ...kept.paths?.[name] }]));
        if (this.settings.middle?.code !== host.code) this.settings.middle = null;
        this.state = '';            // or 'recording', 'showing' or 'rendering'
        this.recorded = this.restore();
        if (!this.recorded && this.settings.path === RECORDED) this.settings.path = 'circle';
        this.bind();
        this.apply();
    }

    get active() { return this.state !== ''; }
    get path() { return this.settings.paths[this.settings.path]; }          // not for a recording
    get seconds() { return this.path ? this.path.seconds : (this.recorded.poses.length - 1) / RATE; }

    // --- Recording ---

    record() {
        this.times = [];
        this.poses = [];
        this.to('recording');
        this.host.play();
    }

    /** Called for every picture on the page; time in ms. */
    note(time) {
        if (this.state !== 'recording') return;
        this.began = this.times.length ? this.began : time;
        const seconds = (time - this.began) / 1000;
        if (this.times.length && seconds - this.times.at(-1) < 0.01) return;
        this.times.push(seconds);
        this.poses.push(this.host.pose());
        this.showTime(seconds);
        if (seconds >= LONGEST) this.stop();
    }

    stopRecording() {
        this.host.pause();
        if (this.times.length < 2 || this.times.at(-1) < 0.5) return this.say('That was too short.');
        this.recorded = { code: this.host.code, window: [innerWidth, innerHeight], poses: regular(this.times, this.poses) };
        this.open = true;
        this.settings.path = RECORDED;
        this.say('');
        try {
            localStorage.setItem(KEPT, JSON.stringify(this.recorded));
        } catch (error) {
            console.error(error);       // it stays until the page is closed
        }
    }

    /** The last recording, when it was made at this airport. */
    restore() {
        try {
            const kept = JSON.parse(localStorage.getItem(KEPT));
            return kept?.code === this.host.code ? kept : null;
        } catch {
            return null;
        }
    }

    // --- Showing it again ---

    /** Part of the window that is in the video. */
    frame() {
        const [width, height] = this.path ? [innerWidth, innerHeight] : this.recorded.window;
        return { ...frameIn(this.host.nightShape() ?? this.settings.shape, width, height), window: height };
    }

    poseOnPath(part) {
        const { settings } = this, frame = this.frame(), runway = settings.path === 'runway' && this.host.runway();
        const { bearing, above, far } = along(settings.path, this.path, runway ? runway.bearing : settings.bearing, part);
        // A narrow picture needs more distance for the same width
        const distance = far * Math.max(1, 1.5 / frame.shape);
        const fov = 2 * Math.atan(Math.tan(USUAL_FOV * Math.PI / 360) * frame.window / frame.height) * 180 / Math.PI;
        const middle = runway ? runway.start : settings.middle?.at ?? AIRPORT;
        return [settings.flights === 'all' ? 1 : part, PLAY_SECONDS / this.path.seconds, 0, 0, fov, ...middle,
            distance, (90 - above) * Math.PI / 180, (180 - bearing) * Math.PI / 180];
    }

    poseAt(seconds) {
        if (this.path) return this.poseOnPath(Math.min(1, seconds / this.seconds));
        const { poses } = this.recorded, { steady } = this.settings;
        if (this.smooth?.poses !== poses || this.smooth.steady !== steady) this.smooth = { poses, steady, path: steadied(poses, steady) };
        const { path } = this.smooth, at = Math.min(seconds * RATE, path.length - 1), i = Math.min(Math.floor(at), path.length - 2);
        return mix(path[i], path[i + 1], at - i);
    }

    show() {
        this.before = this.host.hold(true);
        this.began = null;
        this.to('showing');
    }

    /** Called for every picture on the page while the recording is shown. */
    follow(time) {
        this.began ??= time;
        const seconds = (time - this.began) / 1000;
        if (seconds >= this.seconds) return this.stop();
        this.host.place(this.poseAt(seconds));
        this.showTime(seconds);
    }

    // --- The video ---

    async render() {
        const { settings, host } = this;
        const frame = this.frame();
        const lines = videoLines(frame.shape, settings.lines), [width, height] = pictureSize(frame.shape, lines);
        const scale = frame.height / frame.window, count = Math.max(1, Math.round(this.seconds * settings.fps));
        this.cancelled = false;
        this.before = host.hold(true);
        this.to('rendering');
        this.say('Loading the map…');
        let result;
        try {
            result = await makeVideo({
                fps: settings.fps, count, title: `${settings.path}-${host.code}-${host.period()}`.slice(0, 50), say: text => this.say(text),
                cancelled: () => this.cancelled,
                picture: i => {
                    host.place(this.poseAt(i / settings.fps), scale);
                    return host.take({ width, height, unit: height / frame.height, lines, seed: i, title: settings.title, labels: settings.labels });
                }
            });
        } catch (error) {
            console.error(error);
            result = error.message || 'That did not work.';
        }
        this.stop();
        this.say(result);
    }

    // --- Panel ---

    to(state) {
        this.state = state;
        this.apply();
        this.host.draw();
    }

    stop() {
        const was = this.state;
        if (!was) return;
        this.state = '';
        if (was === 'recording') this.stopRecording();
        else this.host.hold(false, this.before);
        this.apply();
        this.host.resize();
    }

    say(text) { $('clip-progress').textContent = text; }

    showTime(seconds) {
        const text = this.state === 'recording' ? `■ ${length(seconds)}` : `${length(seconds)} of ${length(this.seconds)}`;
        const element = $(this.state === 'recording' ? 'record' : 'clip-length');
        if (element.textContent !== text) element.textContent = text;
    }

    apply() {
        const { state, settings, recorded, path } = this;
        localStorage.setItem('airport-clip-settings', JSON.stringify(settings));
        document.querySelectorAll('[data-clip]').forEach(input => {
            if (input.type === 'checkbox') input.checked = settings[input.dataset.clip];
            else input.value = settings[input.dataset.clip];
            input.disabled = this.active;
        });
        document.querySelectorAll('[data-path]').forEach(input => {
            const value = path?.[input.dataset.path];
            input.closest('[data-part]').hidden = value === undefined;
            // Equal steps of the slider make the distance as many times larger
            if (value !== undefined) input.value = input.type === 'range' && input.dataset.path.startsWith('far') ? Math.log10(value) : value;
            input.disabled = this.active;
        });
        ['above', 'above2', 'far', 'far2'].forEach(name => {
            $(`clip-${name}`).textContent = path?.[name] === undefined ? '' : name.startsWith('far') ? `${Math.round(path[name])} km` : `${Math.round(path[name])}°`;
        });
        $('clip-recorded').disabled = !recorded;
        document.querySelectorAll('[data-clip-path]').forEach(each => { each.hidden = !path; });
        document.querySelectorAll('[data-clip-recorded]').forEach(each => { each.hidden = Boolean(path); });
        $('clip-middle').textContent = settings.path === 'runway' ? 'Towards the runway chosen at the top right.'
            : settings.middle ? 'Around the point you chose.' : 'Around the airport.';
        $('clip-airport').hidden = !settings.middle || settings.path === 'runway';
        $('clip-from').hidden = !path || settings.path === 'runway';
        $('clip-to').hidden = !path?.above2 || settings.path === 'runway';
        $('clip-from').disabled = $('clip-to').disabled = $('clip-airport').disabled = this.active;
        const night = this.host.nightShape();
        document.querySelectorAll('[data-clip-day]').forEach(each => { each.hidden = Boolean(night); });
        document.body.classList.toggle('rendering', state === 'rendering');
        document.body.classList.toggle('held', state === 'rendering' || state === 'showing');
        $('record').textContent = state === 'recording' ? '■ 0:00' : '● Record';
        $('record').setAttribute('aria-pressed', state === 'recording');
        $('record').disabled = state === 'showing' || state === 'rendering';
        ['play', 'position', 'speed'].forEach(id => { $(id).disabled = state === 'showing' || state === 'rendering'; });
        $('clip-open').disabled = this.active;
        $('clip-open').setAttribute('aria-pressed', Boolean(this.open));
        $('clip').hidden = !this.open || state === 'recording';
        $('clip-length').textContent = length(this.seconds);
        $('clip-show').textContent = state === 'showing' ? '■ Stop' : '▶ Watch';
        $('clip-show').disabled = $('clip-delete').disabled = state === 'rendering';
        $('clip-video').hidden = state === 'rendering';
        $('clip-video').disabled = state === 'showing';
        $('clip-cancel').hidden = state !== 'rendering';
        this.showFrame();
    }

    /** Show where the camera begins or ends, without playing. */
    preview(end) {
        if (!this.path || this.active || !this.host.ready()) return;
        // Wave and swing are at their other height halfway
        this.host.look(this.poseOnPath(end && ['wave', 'swing'].includes(this.settings.path) ? 0.5 / Math.max(1, this.path.turn / 360) : end));
    }

    /** Begin, or end, where the user looks from now, around the same point. */
    useView(end) {
        const view = this.host.orbit();
        if (!view) return this.say('First choose Top, Angle, Side or Along: this does not work while you are standing somewhere.');
        const frame = this.frame(), { path, settings } = this;
        const seen = Math.tan(view.fov * Math.PI / 360) * frame.height / frame.window / Math.tan(USUAL_FOV * Math.PI / 360);
        path[`above${end}`] = Math.min(89, Math.max(1, view.above));
        path[`far${end}`] = Math.min(400, Math.max(4, view.far * seen / Math.max(1, 1.5 / frame.shape)));
        if (!end) settings.bearing = view.bearing;
        settings.middle = Math.hypot(view.middle[0], view.middle[2]) < 1 ? null : { code: this.host.code, at: view.middle };
        this.say(end ? 'The clip ends, or is halfway, at this height and distance.' : 'The clip starts from this view.');
        this.apply();
    }

    /** What will be in the video; the night photo shows its own frame. */
    showFrame() {
        if (this.host.nightShape()) return;
        const shown = this.state !== 'rendering' && (this.state === 'recording' || Boolean(this.open));
        const { width, height } = frameIn(this.settings.shape, innerWidth, innerHeight);
        $('night-frame').hidden = !shown;
        Object.assign($('night-frame').style, { width: `${width}px`, height: `${height}px` });
    }

    bind() {
        document.querySelectorAll('[data-clip]').forEach(input => {
            input.oninput = () => {
                const name = input.dataset.clip;
                this.settings[name] = input.type === 'checkbox' ? input.checked : typeof DEFAULTS[name] === 'number' ? Number(input.value) : input.value;
                if (name === 'path') this.say('');
                this.apply();
                if (name === 'path' || name === 'shape') this.preview(0);
            };
        });
        document.querySelectorAll('[data-path]').forEach(input => {
            input.oninput = () => {
                const name = input.dataset.path, value = Number(input.value);
                this.path[name] = input.type === 'range' && name.startsWith('far') ? 10 ** value : value;
                this.apply();
                if (input.type === 'range') this.preview(name.endsWith('2') ? 1 : 0);
            };
        });
        $('clip-from').onclick = () => this.useView('');
        $('clip-to').onclick = () => this.useView('2');
        $('clip-airport').onclick = () => { this.settings.middle = null; this.apply(); this.preview(0); };
        const toggle = () => {
            if (this.state === 'recording') this.stop();
            else if (!this.active && this.host.ready()) this.record();
        };
        $('record').onclick = toggle;
        $('clip-open').onclick = () => {
            this.open = !this.open;
            this.apply();
            if (this.open) this.preview(0);
        };
        $('clip-show').onclick = () => this.state === 'showing' ? this.stop() : this.show();
        $('clip-video').onclick = () => this.render();
        $('clip-cancel').onclick = () => { this.cancelled = true; };
        $('clip-delete').onclick = () => {
            if (this.active) this.stop();
            this.recorded = null;
            this.settings.path = 'circle';
            localStorage.removeItem(KEPT);
            this.say('');
            this.apply();
        };
        // To stop without moving the mouse
        addEventListener('keydown', event => {
            if (event.key.toLowerCase() !== 'r' || event.repeat || event.ctrlKey || event.metaKey || event.altKey
                || event.target.closest('input:not([type=range], [type=checkbox]), select')) return;
            toggle();
        });
        addEventListener('resize', () => this.showFrame());
    }
}
