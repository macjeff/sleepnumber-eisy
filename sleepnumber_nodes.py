import asyncio
import re
import threading
import time
from datetime import datetime

import udi_interface

LOGGER = udi_interface.LOGGER

NA = 999                 # shown as "N/A" on the node pages
HEALTH_EVERY_S = 900     # sleep/health numbers are fetched every 15 minutes
RESET_AFTER_FAILS = 3    # drop the SleepIQ sign-in only after this many failed checks in a row
DOWN_AFTER_S = 1800      # controller Status turns Not Connected after this long without a successful check
IDEMPOTENT = ('sn', 'head', 'foot', 'preset')   # safe to repeat once if a command fails
MOVE_CHECK_S = 2         # while a head/foot move runs, look at the position this often
MOVE_MAX_WAIT_S = 150    # wait at most this long for one move to finish
MOVE_TOLERANCE = 3       # within this many percent of the target counts as arrived
EARLY_NUDGE_S = 2.5        # one extra send this many seconds after the first (wakes an idle base)
RESEND_EVERY_S = 5       # a head/foot move is sent again this often until the target is read (the base moves in bursts)
MAX_RESENDS = 16         # at most this many timed re-sends per move
STALE_FAILS_THRESHOLD = 2  # consecutive head/foot moves that never reach target before flagging it

PRESET_INDEX = {'Not at preset': 0, 'Favorite': 1, 'Read': 2, 'Watch TV': 3, 'Flat': 4, 'Zero G': 5, 'Snore': 6}
PRESET_NAMES = {v: k for k, v in PRESET_INDEX.items()}

SNORE_STEP = 5
SNORE_HOLD_S = 3600

_sn = {'restore': {}, 'loop': None, 'api': None, 'session': None, 'health': {}, 'health_ts': 0.0,
       'p': None, 'fails': 0, 'lock': None, 'last_ok': 0.0, 'down': False, 'ctl': None, 'stale_fails': 0}


def _set(node, driver, value):
    if value is not None:
        node.setDriver(driver, value, True, True)


def _clean(ident):
    return re.sub(r'[^a-z0-9]', '', str(ident).lower())


def _mark_ok(ctl):
    """A check succeeded: controller Status = Connected, clear the notice."""
    _sn['last_ok'] = time.time()
    if _sn['down']:
        LOGGER.warning('SleepNumber: connection to SleepIQ is back')
    _sn['down'] = False
    _set(ctl, 'ST', 1)
    try:
        ctl.poly.Notices.delete('sn_down')
    except Exception:
        pass


def _mark_failure(ctl, why):
    """A check failed. Not Connected right away if nothing has worked since the start, else after DOWN_AFTER_S."""
    now = time.time()
    if _sn['last_ok'] <= 0:
        down = True
        text = 'Sleep Number: no connection (it keeps retrying; restart the plugin if this stays)'
        LOGGER.warning('SleepNumber: could not sign in or reach SleepIQ since the plugin started (%s)', why)
    else:
        down = now - _sn['last_ok'] > DOWN_AFTER_S
        text = 'Sleep Number: no connection (it keeps retrying; restart the plugin if this stays)'
        LOGGER.warning('SleepNumber: no answer for %d minutes (%s)', int((now - _sn['last_ok']) // 60), why)
    if down:
        if not _sn['down']:
            LOGGER.error('SleepNumber: marked Not Connected: %s', text)
        _sn['down'] = True
        _set(ctl, 'ST', 0)
        try:
            ctl.poly.Notices['sn_down'] = text
        except Exception:
            pass


def _mark_stale(label):
    """A head/foot move ran its full wait+resend budget (see _settle) without the position ever
    reaching target. This can happen even while poll()/_mark_ok keeps reporting Connected -- a
    login+fetch can keep succeeding (no exception) while SleepIQ's cloud quietly hands back a
    stale/unchanged position, which _mark_ok/_mark_failure alone never catches. After
    STALE_FAILS_THRESHOLD of these in a row, flag it so it doesn't go unnoticed until someone
    happens to spot the mismatch by hand."""
    _sn['stale_fails'] += 1
    LOGGER.warning('SleepNumber: %s never reached target (%d stale move(s) in a row)', label, _sn['stale_fails'])
    ctl = _sn.get('ctl')
    if ctl is None or _sn['stale_fails'] < STALE_FAILS_THRESHOLD:
        return
    text = 'Sleep Number: commands say OK but the bed position was not changing -- reconnected automatically'
    LOGGER.error('SleepNumber: %s (%d moves in a row never reached target)', text, _sn['stale_fails'])
    _set(ctl, 'GV0', 1)
    try:
        ctl.poly.Notices['sn_stale'] = text
    except Exception:
        pass
    # Auto-heal (a plugin can't restart its
    # own OS process, but a fresh sign-in has the same practical effect and needs no one nearby).
    force_reconnect()


def _mark_stale_ok():
    """A head/foot move reached its target -- clears the stale-move counter/notice."""
    if _sn['stale_fails']:
        LOGGER.info('SleepNumber: a move reached target again, clearing stale-move count')
    _sn['stale_fails'] = 0
    ctl = _sn.get('ctl')
    if ctl is not None:
        _set(ctl, 'GV0', 0)
        try:
            ctl.poly.Notices.delete('sn_stale')
        except Exception:
            pass


def force_reconnect():
    """Forces a fresh SleepIQ sign-in -- used by the Controller's own Reconnect command (so it's
    callable from a program, the app, or Alexa without anyone needing to be near the eisy itself),
    and automatically by _mark_stale once the stale-move threshold is hit. Same practical effect as
    restarting the plugin process, without actually restarting it."""
    loop = _sn['loop']
    if loop is None:
        return

    async def _go():
        await _reset()
        if _sn['p']:
            try:
                await _ensure_login(_sn['p'])
                LOGGER.info('SleepNumber: reconnected (fresh sign-in)')
            except Exception as e:
                LOGGER.warning('SleepNumber: reconnect sign-in failed: %s: %s', type(e).__name__, e)

    asyncio.run_coroutine_threadsafe(_go(), loop)


class SideNode(udi_interface.Node):
    """One sleeper side: occupancy, Sleep Number, head position, health numbers."""
    id = 'snside'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 2},
        {'driver': 'SN', 'value': 50, 'uom': 56},
        {'driver': 'HEAD', 'value': 0, 'uom': 51},
        {'driver': 'PRESS', 'value': 0, 'uom': 56},
        {'driver': 'SCORE', 'value': NA, 'uom': 25},
        {'driver': 'HR', 'value': NA, 'uom': 25},
        {'driver': 'RR', 'value': NA, 'uom': 25},
        {'driver': 'HRV', 'value': NA, 'uom': 25},
        {'driver': 'TIB', 'value': NA, 'uom': 25},
        {'driver': 'PRESET', 'value': 0, 'uom': 25},
    ]

    def __init__(self, polyglot, primary, address, name, bed_id, side):
        super().__init__(polyglot, primary, address, name)
        self.bed_id = bed_id
        self.side = side

    def update(self, d):
        _set(self, 'ST', d.get('in_bed'))
        _set(self, 'SN', d.get('sn'))
        _set(self, 'HEAD', d.get('head'))
        _set(self, 'PRESS', d.get('press'))
        _set(self, 'PRESET', d.get('preset'))
        for key, drv in (('score', 'SCORE'), ('hr', 'HR'), ('rr', 'RR'), ('hrv', 'HRV'), ('tib', 'TIB')):
            if key in d:
                _set(self, drv, d[key] if d[key] is not None else NA)

    def _run(self, kind, value):
        ok, msg, fresh = run_command(kind, self.bed_id, self.side, value)
        if ok:
            LOGGER.info('SleepNumber %s: %s -> %s (%s)', self.name, kind, value, msg)
            if fresh:
                self.update(fresh)
        else:
            LOGGER.error('SleepNumber %s: %s -> %s FAILED: %s', self.name, kind, value, msg)

    def cmd_sn(self, command):
        self._run('sn', int(float(command.get('value'))))

    def cmd_head(self, command):
        self._run('head', int(float(command.get('value'))))

    def cmd_head_flat(self, command=None):
        self._run('head', 0)

    def cmd_preset(self, command):
        self._run('preset', int(float(command.get('value'))))

    def p_fav(self, command=None):
        self._run('preset', 1)

    def p_read(self, command=None):
        self._run('preset', 2)

    def p_tv(self, command=None):
        self._run('preset', 3)

    def p_flat(self, command=None):
        self._run('preset', 4)

    def p_zerog(self, command=None):
        self._run('preset', 5)

    def p_snore(self, command=None):
        # Snore = raise this side's head 5% above where it is now; back to the old position in 1 hour
        self._run('snore', 0)

    def p_partner(self, command=None):
        # Partner Snore = raise the OTHER side's head 5%
        other = 'R' if self.side == 'L' else 'L'
        ok, msg, fresh = run_command('snore', self.bed_id, other, 0)
        if ok:
            LOGGER.info('SleepNumber %s: partner snore -> side %s head +5%% for 1 hour (%s)', self.name, other, msg)
        else:
            LOGGER.error('SleepNumber %s: partner snore FAILED: %s', self.name, msg)

    def p_snore_end(self, command=None):
        self._run('snoreend', 0)

    def p_partner_end(self, command=None):
        other = 'R' if self.side == 'L' else 'L'
        ok, msg, fresh = run_command('snoreend', self.bed_id, other, 0)
        if ok:
            LOGGER.info('SleepNumber %s: partner snore end -> side %s (%s)', self.name, other, msg)
        else:
            LOGGER.error('SleepNumber %s: partner snore end FAILED: %s', self.name, msg)

    def cmd_stop(self, command=None):
        self._run('stop', 0)

    commands = {'SETSN': cmd_sn, 'SETHEAD': cmd_head, 'HEADFLAT': cmd_head_flat, 'SETPRESET': cmd_preset,
                'PFAV': p_fav, 'PREAD': p_read, 'PTV': p_tv, 'PFLAT': p_flat, 'PZEROG': p_zerog,
                'PSNORE': p_snore, 'PPARTNER': p_partner, 'PSNOREEND': p_snore_end, 'PPARTNEREND': p_partner_end, 'STOPMOVE': cmd_stop}


class BedNode(udi_interface.Node):
    """The bed itself: foot position (one control for the whole bed)."""
    id = 'snbed'
    drivers = [
        {'driver': 'ST', 'value': 1, 'uom': 2},
        {'driver': 'FOOT', 'value': 0, 'uom': 51},
    ]

    def __init__(self, polyglot, primary, address, name, bed_id):
        super().__init__(polyglot, primary, address, name)
        self.bed_id = bed_id

    def update(self, d):
        _set(self, 'ST', 1)
        _set(self, 'FOOT', d.get('foot'))

    def _run(self, value):
        ok, msg, fresh = run_command('foot', self.bed_id, None, value)
        if ok:
            LOGGER.info('SleepNumber %s: foot -> %s (%s)', self.name, value, msg)
            if fresh:
                self.update(fresh)
        else:
            LOGGER.error('SleepNumber %s: foot -> %s FAILED: %s', self.name, value, msg)

    def cmd_foot(self, command):
        self._run(int(float(command.get('value'))))

    def cmd_foot_flat(self, command=None):
        self._run(0)

    commands = {'SETFOOT': cmd_foot, 'FOOTFLAT': cmd_foot_flat}


def start_loop():
    if _sn['loop'] is None:
        _sn['loop'] = asyncio.new_event_loop()
        threading.Thread(target=_sn['loop'].run_forever, daemon=True).start()


async def _ensure_login(p):
    import ssl
    import aiohttp
    import certifi
    from asyncsleepiq import AsyncSleepIQ
    if _sn['api'] is not None:
        return _sn['api']
    if _sn['lock'] is None:
        _sn['lock'] = asyncio.Lock()
    async with _sn['lock']:          # only one sign-in at a time (a poll and a command can arrive together)
        if _sn['api'] is not None:
            return _sn['api']
        ctx = ssl.create_default_context(cafile=certifi.where())
        session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=ctx))
        api = AsyncSleepIQ(p['email'], p['password'], client_session=session)
        try:
            await api.login()
            await api.init_beds()
        except Exception:
            await session.close()
            raise
        _sn['api'] = api
        _sn['session'] = session
        return api


async def _reset():
    _sn['api'] = None
    if _sn['session'] is not None:
        try:
            await _sn['session'].close()
        except Exception:
            pass
        _sn['session'] = None


def _actuator(bed, end, side):
    for a in getattr(bed.foundation, 'actuators', []) or []:
        if a.actuator.value == end and (side is None or a.side.value == side):
            return a
    return None


def _summaries(bed):
    """Plain dicts for the bed node and each sleeper side of one bed."""
    foot = [a.position for a in (getattr(bed.foundation, 'actuators', []) or []) if a.actuator.value == 'F']
    out = [('bed', bed.id, None, bed.name, {'foot': foot[0] if foot else None})]
    for s in bed.sleepers:
        head = _actuator(bed, 'H', s.side.value)
        if head is None:
            head = _actuator(bed, 'H', '-')   # single/shared head (side NONE)
        d = {'in_bed': 1 if s.in_bed else 0, 'sn': int(s.sleep_number), 'press': int(s.pressure),
             'head': head.position if head is not None else None}
        for pr in (getattr(bed.foundation, 'presets', []) or []):
            if pr.side.value in (s.side.value, '-'):
                d['preset'] = PRESET_INDEX.get(pr.preset, 0)
                break
        d.update(_sn['health'].get(bed.id + s.side.value, {}))
        out.append(('side', bed.id, s.side.value, s.name or ('Side ' + s.side.value), d))
    return out


async def _health(bed):
    for s in bed.sleepers:
        try:
            sd = await s.get_sleep_data(datetime.now())
        except Exception as e:
            LOGGER.warning('SleepNumber: sleep data for %s not available (%s)', s.name, type(e).__name__)
            continue
        if sd is None:
            continue
        dur = getattr(sd, 'duration', None)
        key = bed.id + s.side.value
        prev = _sn['health'].get(key, {})
        score = getattr(sd, 'sleep_score', None)
        if not score:
            score = prev.get('score')     # SleepIQ has no score yet: keep the last good one, not 0
        _sn['health'][key] = {
            'score': score,
            'hr': getattr(sd, 'heart_rate', None),
            'rr': getattr(sd, 'respiratory_rate', None),
            'hrv': getattr(sd, 'hrv', None),
            'tib': int(round(dur / 60)) if dur else None,
        }


async def _refresh(api):
    await api.fetch_bed_statuses()
    for bed in api.beds.values():
        if getattr(bed.foundation, 'type', ''):
            await bed.foundation.update_foundation_status()


async def _refresh_positions(api):
    """Position-only read (head/foot actuators): quicker than a full refresh, used while a move runs."""
    for bed in api.beds.values():
        if getattr(bed.foundation, 'type', ''):
            await bed.foundation.update_foundation_status()


async def _poll_async(p):
    _sn['p'] = p                      # remembered so a command can sign in again by itself
    api = await _ensure_login(p)
    try:
        await _refresh(api)
        if time.time() - _sn['health_ts'] > HEALTH_EVERY_S:
            for bed in api.beds.values():
                await _health(bed)
            _sn['health_ts'] = time.time()
    except Exception:
        _sn['fails'] += 1
        if _sn['fails'] >= RESET_AFTER_FAILS:
            LOGGER.warning('SleepNumber: %d failed checks in a row, signing in again next time', _sn['fails'])
            _sn['fails'] = 0
            await _reset()
        raise
    _sn['fails'] = 0
    items = []
    for bed in api.beds.values():
        items.extend(_summaries(bed))
    return items


async def _restore(bed_id, side, key):
    info = _sn['restore'].pop(key, None)
    api = _sn['api']
    if not info or api is None or bed_id not in api.beds:
        return
    try:
        await _refresh(api)
        act = _actuator(api.beds[bed_id], 'H', side) or _actuator(api.beds[bed_id], 'H', '-')
        if act is None:
            return
        if abs(act.position - info['target']) <= 3:
            await act.set_position(info['prev'])
            LOGGER.info('SleepNumber snore: side %s head returned to %s', side, info['prev'])
        else:
            LOGGER.info('SleepNumber snore: side %s head was moved by hand (now %s), not restoring', side, act.position)
    except Exception as e:
        LOGGER.error('SleepNumber snore restore failed: %s: %s', type(e).__name__, e)


async def _settle(api, getpos, again, value, label):
    """Wait until this move has finished before returning, so the next command is not started while this one still
    moves (the base can only move one side at a time). The base moves a long way in bursts and stops by itself
    between them, and the position reading comes late, so instead of waiting for a stop to show up the same command
    is sent again every RESEND_EVERY_S seconds (at most MAX_RESENDS times) until the position reading reaches the
    target."""
    started = time.time()
    last_send = started
    resends = 0
    nudged = False
    last = None
    # do not wait for the (slow) position reading: send the move a second time right away to wake an idle base
    await asyncio.sleep(EARLY_NUDGE_S)
    nudged = True
    last_send = time.time()
    LOGGER.info('SleepNumber: %s early second send (after %.1f s)', label, EARLY_NUDGE_S)
    await again()
    while time.time() - started < MOVE_MAX_WAIT_S:
        await asyncio.sleep(MOVE_CHECK_S)
        await _refresh_positions(api)
        pos = getpos()
        if pos is None:
            return
        last = pos
        if abs(pos - value) <= MOVE_TOLERANCE:
            LOGGER.info('SleepNumber: %s reached %s (target %s) after about %d s, %d timed resend(s)', label, pos, value, int(time.time() - started), resends)
            _mark_stale_ok()
            return
        if not nudged and time.time() - started >= EARLY_NUDGE_S:
            # the base often idles right after the other side finishes; one early second send wakes it up
            nudged = True
            last_send = time.time()
            LOGGER.info('SleepNumber: %s at %s (target %s), early second send', label, pos, value)
            await again()
            continue
        if time.time() - last_send >= RESEND_EVERY_S:
            if resends >= MAX_RESENDS:
                LOGGER.warning('SleepNumber: %s at %s (target %s), gave up after %d resends', label, pos, value, resends)
                return
            resends += 1
            last_send = time.time()
            LOGGER.info('SleepNumber: %s at %s (target %s), sending it again (%d of %d)', label, pos, value, resends, MAX_RESENDS)
            await again()
    LOGGER.warning('SleepNumber: %s still not at target after %d s (at %s, target %s), moving on', label, MOVE_MAX_WAIT_S, last, value)
    _mark_stale(label)


async def _command_once(kind, bed_id, side, value):
    api = _sn['api']
    if api is None and _sn['p']:
        try:
            api = await _ensure_login(_sn['p'])      # signed out (for example after a timeout): sign in first
            LOGGER.info('SleepNumber: signed in again to send a command')
        except Exception as e:
            return False, 'could not sign in to SleepIQ (%s)' % type(e).__name__, None
    if api is None or bed_id not in api.beds:
        return False, 'not connected to SleepIQ yet', None
    bed = api.beds[bed_id]
    if kind == 'sn':
        sleeper = next((s for s in bed.sleepers if s.side.value == side), None)
        if sleeper is None:
            return False, 'side not found', None
        await sleeper.set_sleepnumber(value)
    elif kind == 'head':
        act = _actuator(bed, 'H', side) or _actuator(bed, 'H', '-')
        if act is None:
            return False, 'no head control on this side', None
        await act.set_position(value)
        LOGGER.info('SleepNumber: head %s sent toward %s', side, value)

        def _pos():
            a = _actuator(api.beds[bed_id], 'H', side) or _actuator(api.beds[bed_id], 'H', '-')
            return None if a is None else a.position

        async def _again():
            a = _actuator(api.beds[bed_id], 'H', side) or _actuator(api.beds[bed_id], 'H', '-')
            if a is not None:
                await a.set_position(value)

        await _settle(api, _pos, _again, value, 'head ' + str(side))
    elif kind == 'preset':
        pre = next((pr for pr in (getattr(bed.foundation, 'presets', []) or []) if pr.side.value in (side, '-')), None)
        if pre is None or value not in PRESET_NAMES or value == 0:
            return False, 'preset not available', None
        await pre.set_preset(PRESET_NAMES[value])
    elif kind == 'snore':
        await _refresh(api)
        act = _actuator(bed, 'H', side) or _actuator(bed, 'H', '-')
        if act is None:
            return False, 'no head control on this side', None
        key = (bed_id, side)
        old = _sn['restore'].pop(key, None)
        if old:
            old['handle'].cancel()
        prev = old['prev'] if old else act.position
        target = min(100, act.position + SNORE_STEP)
        await act.set_position(target)
        loop = asyncio.get_running_loop()
        handle = loop.call_later(SNORE_HOLD_S, lambda: asyncio.ensure_future(_restore(bed_id, side, key)))
        _sn['restore'][key] = {'prev': prev, 'target': target, 'handle': handle}
        LOGGER.info('SleepNumber snore: side %s head %s -> %s, will return to %s in %d s', side, act.position, target, prev, SNORE_HOLD_S)
    elif kind == 'snoreend':
        key = (bed_id, side)
        info = _sn['restore'].get(key)
        if not info:
            return True, 'nothing to return', None
        info['handle'].cancel()
        await _restore(bed_id, side, key)
    elif kind == 'stop':
        await bed.foundation.stop_motion(side)
    elif kind == 'foot':
        acts = [a for a in (getattr(bed.foundation, 'actuators', []) or []) if a.actuator.value == 'F']
        if not acts:
            return False, 'no foot control on this bed', None
        for a in acts:
            await a.set_position(value)
        LOGGER.info('SleepNumber: foot sent toward %s', value)

        def _fpos():
            fa = [x for x in (getattr(api.beds[bed_id].foundation, 'actuators', []) or []) if x.actuator.value == 'F']
            return fa[0].position if fa else None

        async def _fagain():
            for x in [x for x in (getattr(api.beds[bed_id].foundation, 'actuators', []) or []) if x.actuator.value == 'F']:
                await x.set_position(value)

        await _settle(api, _fpos, _fagain, value, 'foot')
    else:
        return False, 'unknown command', None
    if kind not in ('head', 'foot'):
        # a head/foot move has just refreshed the positions in its settle loop, so no extra wait there
        await asyncio.sleep(1)
        await _refresh(api)
    for k, b, sd, name, d in _summaries(bed):
        if kind == 'foot' and k == 'bed':
            return True, 'ok (the bed takes a little while to move)', d
        if kind != 'foot' and k == 'side' and sd == side:
            return True, 'ok', d
    return True, 'ok', None


async def _command_async(kind, bed_id, side, value):
    try:
        return await _command_once(kind, bed_id, side, value)
    except Exception as e:
        if kind not in IDEMPOTENT:
            raise
        LOGGER.warning('SleepNumber %s failed once (%s: %s); signing in again and retrying once', kind, type(e).__name__, e)
        await _reset()
        await asyncio.sleep(2)
        return await _command_once(kind, bed_id, side, value)


def run_command(kind, bed_id, side, value):
    """Returns (ok, message, refreshed summary or None)."""
    loop = _sn['loop']
    if loop is None:
        return False, 'not ready', None
    try:
        return asyncio.run_coroutine_threadsafe(_command_async(kind, bed_id, side, value), loop).result(timeout=240)
    except Exception as e:
        return False, '%s: %s' % (type(e).__name__, e), None


def close_sleepnumber():
    if _sn['loop'] is not None:
        try:
            asyncio.run_coroutine_threadsafe(_reset(), _sn['loop']).result(timeout=10)
        except Exception:
            pass


def poll(ctl, add_nodes=False):
    p = getattr(ctl, '_params', {}) or {}
    if not p.get('email') or not p.get('password'):
        _mark_failure(ctl, 'no email or password set')
        return False
    start_loop()
    _sn['ctl'] = ctl
    try:
        items = asyncio.run_coroutine_threadsafe(_poll_async(p), _sn['loop']).result(timeout=120)
    except Exception as e:
        LOGGER.error('SleepNumber poll failed: %s: %s', type(e).__name__, e)
        _mark_failure(ctl, type(e).__name__)
        return False
    _mark_ok(ctl)
    for kind, bed_id, side, name, d in items:
        if kind == 'bed':
            addr = ctl.poly.getValidAddress('snbed' + _clean(bed_id)[-6:])
            node = ctl.poly.getNode(addr)
            if node is None:
                if not add_nodes:
                    continue
                node = ctl.poly.addNode(BedNode(ctl.poly, ctl.address, addr,
                                                ctl.poly.getValidName((name or 'Sleep Number') + ' Bed'), bed_id))
        else:
            addr = ctl.poly.getValidAddress('sn' + side.lower() + _clean(bed_id)[-6:])
            node = ctl.poly.getNode(addr)
            if node is None:
                if not add_nodes:
                    continue
                node = ctl.poly.addNode(SideNode(ctl.poly, ctl.address, addr,
                                                 ctl.poly.getValidName(name + ' Side'), bed_id, side))
        node.update(d)
    return True
