// SubGHz page: a log of remotes, doorbells and other short transmissions. Tuning is in
// listen.js; the server finds the transmissions and rtl_433 names the devices.
'use strict';

const BANDS = ['315', '433.92', '868.3', '915'];
const PAGE = {
    api: '/api/subghz', ws: '/ws/subghz', bandKey: 'subghz-band',
    onStatus, channelHz: band => band * 1e6, channelUnder: () => null,
    nearHz: 800e3, nearTick: 200e3, tuneText: band => `${band} MHz`,
    known: () => [],
    stopped: showLog,
};
const KINDS = { pulses: 'Pulses (OOK)', FSK: 'Two tones (FSK)', carrier: 'Steady carrier' };

let channel = BANDS.includes(localStorage.getItem(PAGE.bandKey)) ? localStorage.getItem(PAGE.bandKey) : '433.92';
let names = JSON.parse(localStorage.getItem('subghz-names') || '{}');       // device key -> own name
let transmissions = [];                             // newest first
let version = -1;
let selected = null;                                // id; null follows the newest

const nameOf = band => `${band} MHz`;               // for the waterfall
const titleOf = each => names[each.key] || each.name;
const words = text => String(text).replaceAll('_', ' ').replace(/^./, first => first.toUpperCase());
const select = () => {};                            // the flag above the waterfall does nothing

/** The few facts that tell one press from another. */
const brief = ({ facts }) => ['command', 'state', 'code', 'button', 'unit', 'channel', 'temperature_C']
    .filter(name => name in facts).slice(0, 2)
    .map(name => name === 'temperature_C' ? `${facts[name]} °C` : ['command', 'state'].includes(name)
        ? words(facts[name]) : `${words(name)} ${facts[name]}`).join(', ');

function logRow(each) {
    const row = h('button', { className: 'row', onclick: () => { selected = each === transmissions[0] ? null : each.id; showLog(); } },
        h('span', { className: 'name' }, titleOf(each)),
        h('span', { className: 'right' }, new Date(each.time).toLocaleTimeString()),
        h('span', { className: 'line2' }, brief(each) || `${each.duration_ms} ms`),
        h('span', { className: 'right line2' }, `${each.mhz.toFixed(2)} MHz, ${each.strength_db} dB`));
    row.classList.toggle('selected', each === shownOne());
    return row;
}

const shownOne = () => transmissions.find(({ id }) => id === selected) || transmissions[0];

function showLog() {
    const count = transmissions.length;
    $('name').textContent = count ? `${count} transmission${count === 1 ? '' : 's'}` : 'Nothing heard yet';
    $('channels').replaceChildren(...(count ? transmissions.map(logRow)
        : [h('p', { className: 'empty' }, 'Transmissions appear here as soon as they are heard.')]));
    const each = shownOne();
    $('sensor-empty').hidden = !!each;
    $('sensor-body').hidden = !each;
    $('sensor-empty').textContent = listening
        ? 'Waiting for a transmission. Press a remote or a doorbell nearby, or wait for an alarm sensor or weather station.'
        : 'Press Listen to see what remotes, doorbells and other devices nearby send.';
    if (!each) return;
    const times = each.key ? transmissions.filter(({ key }) => key === each.key).length : 0;
    $('sensor-name').textContent = titleOf(each);
    $('sensor-note').textContent = [
        names[each.key] && each.name,
        times > 1 && `heard ${times} times`,
        !each.key && each.name.startsWith('Unknown') && 'no known device sends like this',
    ].filter(Boolean).join(', ');
    $('rename').hidden = !each.key;
    const facts = [
        ['Time', new Date(each.time).toLocaleTimeString()], ['Frequency', `${each.mhz.toFixed(3)} MHz`],
        ['Strength', `${each.strength_db} dB`], ['Duration', `${each.duration_ms} ms`], ['Sent as', KINDS[each.kind]],
        ...Object.entries(each.facts).map(([name, value]) => [words(name), String(value)]),
    ];
    $('facts').replaceChildren(...facts.map(([label, value]) => h('div', {}, h('dt', {}, label), h('dd', {}, value))));
    drawPulses(each);
}

function drawPulses({ kind, pulses_us: runs }) {
    $('pulses').hidden = kind !== 'pulses' || runs.length < 3;
    if ($('pulses').hidden) return;
    const total = runs.reduce((sum, run) => sum + run, 0);
    let x = 0, path = 'M0 52';
    runs.forEach((run, i) => {
        const y = i % 2 ? 52 : 4;
        path += `V${y}`;
        x += run / total * 1000;
        path += `H${x.toFixed(2)}`;
    });
    $('pulses').querySelector('path').setAttribute('d', path);
    $('pulses-length').textContent = `${(total / 1000).toFixed(total < 10000 ? 1 : 0)} ms`;
}

async function onStatus(status) {
    joinReception(status, BANDS);
    if (status.version !== version) {
        version = status.version;
        const reply = await getJson('/api/subghz/transmissions').catch(() => null);
        if (!reply) version = -1;                   // try again with the next status
        else if (reply.version >= version) {
            ({ transmissions } = reply);
            showLog();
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
        showLog();
    }
}

$('rename').onclick = () => {
    const { key } = shownOne();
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
    localStorage.setItem('subghz-names', JSON.stringify(names));
    $('place').hidden = true;
    showLog();
};

buildBands(BANDS, showLog);
showLog();
startPage();
