"""Self-healing for a SleepIQ sign-in that came back without the adjustable base.

The library treats any unsuccessful answer to its base question as "no base",
so every head, foot and preset command is refused until the next sign-in.
This wraps the command and the routine check in sleepnumber_nodes: sign in
again, send the same command again, and flag it if that does not help.
"""
import asyncio
import os

from udi_interface import LOGGER

import sleepnumber_nodes as sn

_SEEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'persist', 'base_seen')
RETRY_WAITS = (3, 15)      # seconds before each new sign-in and resend
FLAG_AFTER_CHECKS = 3      # routine checks in a row without the base before flagging
NO_BASE = ('no head control on this side', 'no foot control on this bed',
           'preset not available', 'not connected to SleepIQ yet')

_state = {'installed': False, 'missing': 0, 'flagged': None}


def _has_base(api):
    return any(getattr(b.foundation, 'actuators', None) for b in api.beds.values())


def _flag(bad):
    """Commands Not Taking Effect (GV0) on the controller, plus a notice."""
    ctl = sn._sn.get('ctl')
    if ctl is None or _state['flagged'] == bad:
        return
    first = _state['flagged'] is None
    _state['flagged'] = bad
    try:
        if bad:
            sn._set(ctl, 'GV0', 1)
            ctl.poly.Notices['sn_base'] = 'Sleep Number: SleepIQ is not reporting the bed base, so the bed cannot be moved (it keeps retrying)'
        else:
            if not first:
                sn._set(ctl, 'GV0', 0)
            ctl.poly.Notices.delete('sn_base')
    except Exception as ex:
        LOGGER.warning('SleepNumber: could not update the bed base flag: %s', ex)


def _base_ok():
    _state['missing'] = 0
    if not os.path.exists(_SEEN):
        try:
            os.makedirs(os.path.dirname(_SEEN), exist_ok=True)
            with open(_SEEN, 'w') as f:
                f.write('1')
        except Exception as ex:
            LOGGER.warning('SleepNumber: could not remember the bed base: %s', ex)
    _flag(False)


def install():
    if _state['installed']:
        return
    command_once = sn._command_once
    poll_async = sn._poll_async

    async def healing_command(kind, bed_id, side, value):
        result = await command_once(kind, bed_id, side, value)
        retried = False
        for wait in RETRY_WAITS:
            if result[0] or result[1] not in NO_BASE:
                break
            api = sn._sn['api']
            if result[1] == 'preset not available' and api is not None and _has_base(api):
                break
            LOGGER.warning('SleepNumber: %s refused (%s); signing in again and resending', kind, result[1])
            retried = True
            await sn._reset()
            await asyncio.sleep(wait)
            result = await command_once(kind, bed_id, side, value)
        if retried:
            if result[0]:
                LOGGER.warning('SleepNumber: %s worked after signing in again', kind)
                _base_ok()
            else:
                LOGGER.error('SleepNumber: %s still refused after signing in again: %s', kind, result[1])
                _flag(True)
        return result

    async def healing_poll(p):
        items = await poll_async(p)
        api = sn._sn['api']
        if api is not None:
            if _has_base(api):
                _base_ok()
            elif os.path.exists(_SEEN):
                _state['missing'] += 1
                LOGGER.warning('SleepNumber: the bed base is missing from this sign-in (%d in a row), signing in again next check', _state['missing'])
                if _state['missing'] >= FLAG_AFTER_CHECKS:
                    _flag(True)
                await sn._reset()
        return items

    sn._command_once = healing_command
    sn._poll_async = healing_poll
    _state['installed'] = True
