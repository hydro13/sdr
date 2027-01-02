// Makes a video on the receiver computer, from pictures that the browser draws one by one.

const WIDEST = 3840;                // pixels, for the encoder of the graphics card

const even = value => 2 * Math.round(value / 2);

/** Width and height in pixels; lines is the short side, shape is width / height. */
export function pictureSize(shape, lines) {
    return shape >= 1 ? [even(lines * shape), lines] : [lines, even(lines / shape)];
}

/** The short side for which a video is not too wide. */
export const videoLines = (shape, lines) => Math.min(lines, 2 * Math.floor(WIDEST / Math.max(shape, 1 / shape) / 2));

/** Largest part with this shape, like '16:9', of a window. */
export function frameIn(shape, width, height) {
    const [across, down] = shape.split(':').map(Number), ratio = across / down;
    const high = Math.min(height, width / ratio);
    return { width: high * ratio, height: high, shape: ratio };
}

export function download(address, name) {
    Object.assign(document.createElement('a'), { href: address, download: name }).click();
}

async function api(path, options) {
    const response = await fetch(`/api/adsb/videos${path}`, options);
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'The receiver computer does not answer.');
    return response.json();
}

/**
 * picture(i) gives a canvas, or a promise of one. The last picture stays for some more pictures (hold).
 * Returns a text about the saved video.
 */
export async function makeVideo({ fps, count, hold = 0, title, picture, say, cancelled }) {
    const all = count + hold, began = performance.now();
    let id = null, blob = null, sending = Promise.resolve();
    try {
        for (let i = 0; i < all; i++) {
            if (cancelled()) throw new Error('The video was cancelled.');
            if (i < count) {
                const paper = await picture(i);
                blob = await new Promise(done => paper.toBlob(done, 'image/jpeg', 0.96));
                if (!blob) throw new Error('This computer cannot make a picture that large.');
                id ??= (await api('', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ width: paper.width, height: paper.height, fps, title }) })).id;
            }
            await sending;
            sending = api(`/${id}/${i}`, { method: 'PUT', body: blob, headers: { 'Content-Type': 'image/jpeg' } });
            sending.catch(() => {});
            const left = (performance.now() - began) / (i + 1) * (all - i - 1) / 1000;
            say(`Making the video: ${Math.floor((i + 1) / all * 100)}%, ${left > 90 ? `${Math.round(left / 60)} min` : `${Math.ceil(left)} s`} left`);
        }
        await sending;
        say('Finishing the video…');
        const made = await api(`/${id}/finish`, { method: 'POST' });
        id = null;
        download(`/api/adsb/videos/${made.name}`, made.name);
        return `Video saved: ${made.name}, ${(made.bytes / 1e6).toFixed(1)} MB.`;
    } finally {
        if (id) await api(`/${id}`, { method: 'DELETE' }).catch(() => {});
    }
}
