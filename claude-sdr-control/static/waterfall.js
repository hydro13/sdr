// Waterfall of the airband, FM radio, weather, SubGHz and APRS pages: everything the HackRF receives around the
// channel. See PAGE in those pages.
'use strict';

const MAX_ROWS = 800;                               // 80 seconds
const ROW_HEIGHT = 2;                               // pixels

const view = $('waterfall');
const draw = view.getContext('2d', { alpha: false });
let rows = [];                                      // newest first
let near = !$('near');                              // without a choice of width: always near

// Dark blue for noise, through orange, to white for 35 dB and more
const COLORS = Array.from({ length: 256 }, (_, level) => {
    const t = Math.max(0, Math.min(1, (level - 25) / 175));
    return [Math.min(1, t * 2.2), Math.max(0, t * 1.5 - 0.3), t < 0.3 ? 0.15 + t : Math.max(0.1, t * 3 - 2)]
        .map(c => Math.round(255 * Math.max(0, Math.min(1, c))));
});

function range() {
    const span = near || !rows.length ? PAGE.nearHz : (rows[0].levels.length - 1) * rows[0].binHz;
    const center = near || !rows.length ? PAGE.channelHz(channel) : rows[0].center;
    return { from: center - span / 2, perPixel: span / view.width };
}

/** Strongest level between two frequencies, and where it is. */
function strongest(row, from, to) {
    const middle = (row.levels.length - 1) / 2;
    const index = hz => Math.round((hz - row.center) / row.binHz + middle);
    let level = 0, hz = from;
    for (let i = Math.max(0, index(from)); i <= Math.min(row.levels.length - 1, index(to)); i++) {
        if (row.levels[i] > level) [level, hz] = [row.levels[i], row.center + (i - middle) * row.binHz];
    }
    return { level, hz };
}

function paintRow(image, y, row, { from, perPixel }) {
    for (let x = 0; x < image.width; x++) {
        const hz = from + x * perPixel;
        const color = COLORS[strongest(row, hz, hz + perPixel).level];
        for (let line = 0; line < ROW_HEIGHT; line++) {
            image.data.set([...color, 255], ((y * ROW_HEIGHT + line) * image.width + x) * 4);
        }
    }
}

/** Frequencies and the names of the channels above the waterfall. */
function paintScale() {
    const { from, perPixel } = range();
    const toX = hz => (hz - from) / perPixel;
    const items = [];
    const tick = near ? PAGE.nearTick : view.width < 600 ? 400e3 : 200e3;
    for (let hz = Math.ceil(from / tick) * tick; toX(hz) < view.width; hz += tick) {
        const x = toX(hz);
        if (x < 22 || x > view.width - 22) continue;
        items.push(h('span', { className: 'tick', style: `left:${x}px` }, (hz / 1e6).toFixed(near && PAGE.nearTick < 1e5 ? 3 : 1)));
    }
    // The tuned channel first, so that its name is never the one left out
    const known = [channel, ...PAGE.known().filter(ch => ch !== channel)];
    const used = [];
    for (const ch of new Set(known)) {
        const x = toX(PAGE.channelHz(ch));
        if (x < 0 || x > view.width) continue;
        const name = nameOf(ch) || ch;
        const half = name.length * 3.3 + 8;
        const fits = (ch === channel || (x > half && x < view.width - half))
            && !used.some(([at, width]) => Math.abs(at - x) < width + half);
        if (fits) used.push([x, half]);
        const flag = h('button', {
            className: fits ? '' : 'bare', title: PAGE.tuneText(ch), ariaLabel: PAGE.tuneText(ch),
            style: `left:${x}px`, onclick: () => select(ch),
        }, fits ? name : '');
        flag.setAttribute('aria-pressed', ch === channel);
        items.push(flag);
    }
    $('scale').replaceChildren(...items);
    $('marker').hidden = !rows.length;
    $('marker').style.left = `${Math.round(toX(PAGE.channelHz(channel)))}px`;
}

let shown = '';
function paint(added) {
    const area = range();
    const key = `${area.from} ${area.perPixel}`;
    const height = view.height - ROW_HEIGHT;
    if (added && key === shown) {                   // only the new row; the others move down
        draw.drawImage(view, 0, 0, view.width, height, 0, ROW_HEIGHT, view.width, height);
        const image = draw.createImageData(view.width, ROW_HEIGHT);
        paintRow(image, 0, rows[0], area);
        draw.putImageData(image, 0, 0);
        return;
    }
    draw.fillStyle = `rgb(${COLORS[0]})`;
    draw.fillRect(0, 0, view.width, view.height);
    const count = Math.min(rows.length, Math.ceil(view.height / ROW_HEIGHT));
    if (count) {
        const image = draw.createImageData(view.width, count * ROW_HEIGHT);
        for (let y = 0; y < count; y++) paintRow(image, y, rows[y], area);
        draw.putImageData(image, 0, 0);
    }
    shown = key;
    paintScale();
}

function addSpectrum({ center_hz, bin_hz, levels }) {
    if (!levels) return;
    rows.unshift({ center: center_hz, binHz: bin_hz, levels: Uint8Array.from(atob(levels), c => c.charCodeAt(0)) });
    rows.length = Math.min(rows.length, MAX_ROWS);
    $('waterfall-empty').hidden = true;
    paint(true);
}

function channelAtMouse(event) {
    const { from, perPixel } = range();
    return PAGE.channelUnder(from + (event.offsetX * view.width / view.clientWidth) * perPixel, perPixel);
}

view.onmousemove = event => {
    const ch = channelAtMouse(event);
    const pointer = $('pointer');
    pointer.hidden = !ch;
    if (!ch) return;
    pointer.textContent = PAGE.tuneText(ch);
    const left = event.offsetX + 14;
    pointer.style.left = `${left + pointer.offsetWidth > view.clientWidth ? event.offsetX - 14 - pointer.offsetWidth : left}px`;
    pointer.style.top = `${event.offsetY + 14}px`;
};
view.onmouseleave = () => { $('pointer').hidden = true; };
view.onclick = event => {
    const ch = channelAtMouse(event);
    if (ch) select(ch);
};
for (const button of document.querySelectorAll('#zoom button')) {
    button.onclick = () => {
        near = button.id === 'near';
        $('wide').setAttribute('aria-pressed', !near);
        $('near').setAttribute('aria-pressed', near);
        paint();
    };
}
$('legend-bar').style.background = `linear-gradient(90deg, ${[25, 60, 95, 130, 165, 200].map(level => `rgb(${COLORS[level]})`)})`;
new ResizeObserver(() => {
    const { clientWidth, clientHeight } = $('spectrum');
    if (!clientWidth || !clientHeight) return;      // hidden
    view.width = clientWidth;
    view.height = clientHeight;
    paint();
}).observe($('spectrum'));
