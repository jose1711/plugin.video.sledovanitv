# -*- coding: utf-8 -*-
import sys
import xbmcgui
import xbmcplugin
import xbmcaddon
from resources.lib.provider import is_tfm

from datetime import datetime
import time
import re

from resources.lib.session import Session
from resources.lib.channels import Channels
from resources.lib.api import call_api, call_graphql
from resources.lib.epg import get_epg_date, get_live_epg, epg_listitem, kodi_version
from resources.lib.utils import display_message, display_dialog_pin, stream_caps, log_message

def set_stream_properties(list_item, archive=False, fromstart=False):
    """Nastaví přehrávání streamu (inputstream.adaptive, nebo nativní přehrávač Kodi).
    U archivu a nahrávek se podle nastavení používá nativní přehrávač (inputstream.adaptive po převinutí zasekává obraz)"""
    if not archive:
        prop = list_item.setProperty
        prop('inputstream', 'inputstream.adaptive')
        if kodi_version < 21: # od Kodi 21 deprecated, typ manifestu se detekuje automaticky
            prop('inputstream.adaptive.manifest_type', 'hls')
        if fromstart:
            prop('inputstream.adaptive.play_timeshift_buffer', 'true')
        else: # odstup od živého okraje; výchozích 16 s je u 10s segmentů jen 1 segment a obraz se zasekává
            prop('inputstream.adaptive.live_delay', '30')
    list_item.setMimeType('application/vnd.apple.mpegurl')
    list_item.setContentLookup(False)

def get_program_info(channelKey, epgId):
    """Vrací údaje o přehrávaném pořadu z EPG (pořad a následující pořad)"""
    try:
        if epgId:
            match = re.match(r'[^:]+:(\d{4})-?(\d{2})-?(\d{2})', epgId)
            if not match:
                return None, None
            epg = get_epg_date(channelKey=channelKey, date=f"{match.group(1)}-{match.group(2)}-{match.group(3)}")
            program = next((item for item in epg.values() if item['epgId'] == epgId), None)
            next_program = None
            if program and program['start'] <= time.time() < program['end']: # právě vysílaný pořad (živé vysílání)
                next_program = min((item for item in epg.values() if item['start'] >= program['end']), key=lambda item: item['start'], default=None)
            return program, next_program
        epg_now, epg_next = get_live_epg()
        return epg_now.get(channelKey), epg_next.get(channelKey)
    except Exception as e:
        log_message(f"Chyba při načtení údajů o pořadu: {e!r}")
        return None, None

def set_program_info(list_item, channel, channelKey, epgId):
    """Doplní do přehrávané položky informace o pořadu (název, popis, plakát). Vrací údaje o pořadu, nebo None"""
    program, next_program = get_program_info(channelKey, epgId)
    if not program:
        return None
    program = dict(program)
    if next_program:
        fmt_time = lambda ts: datetime.fromtimestamp(ts).strftime('%H:%M')
        program['description'] = f"{program.get('description', '')}\n\n[COLOR=darkgray]{xbmcaddon.Addon().getLocalizedString(30155)}\n{next_program['title']} | {fmt_time(next_program['start'])} - {fmt_time(next_program['end'])}[/COLOR]"
    list_item.setLabel(program['title'])
    epg_listitem(list_item=list_item, epg=program, icon=channel.get('logo'))
    return program

def play_stream(channelKey, epgId, fromstart=False):
    """Ošetřuje spuštění streamu"""
    addon = xbmcaddon.Addon()
    channels_list = Channels().get_channels_list()
    channel = channels_list[channelKey]
    unlocked = False
    if channel['parentLocked'] == True:
        pin = str(addon.getSetting('pin'))
        if pin in ('1621', ''): # pokud neni PIN nastaveny, nebo ma vychozi hodnotu, zobrazi se dotaz
            pin = display_dialog_pin()
            if len(str(pin)) != 4:
                pin = '1621'
        data = call_api(api='pin-unlock', data={'pin': pin, 'PHPSESSID': Session().sessionid})
        if 'err' in data or data.get('status', 0) != 1:
            display_message(addon.getLocalizedString(30094))
            xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
            return
        unlocked = True

    if epgId is None or channel['timeshift'] == False:
        if is_tfm():
            playlist = call_api(api='playlist', data={'format': 'm3u8', 'quality': 40, 'capabilities': stream_caps, 'PHPSESSID': Session().sessionid})
            url = next((item.get('url') for item in playlist.get('channels', []) if item.get('id') == channelKey), None)
        else:
            url = 'http://sledovanitv.cz/vlc/api-channel/' + channelKey + ".m3u8?quality=40&capabilities=h265,adaptive&PHPSESSID=" + Session().sessionid
    else:
        data = call_api(api='event-timeshift', data={'format': 'm3u8', 'quality': '40', 'capabilities': stream_caps, 'eventId': epgId, 'PHPSESSID': Session().sessionid})
        url = data.get('url') if 'err' not in data and data.get('status', 0) == 1 else None
    if unlocked:
        call_api(api='pin-lock', data={'PHPSESSID': Session().sessionid})
    if not url:
        display_message(addon.getLocalizedString(30095))
        xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
        return

    list_item = xbmcgui.ListItem(path=url)
    program = set_program_info(list_item, channel, channelKey, epgId)
    # archiv = už skončený pořad; právě vysílaný pořad (např. ze seznamu živého vysílání) se přehrává jako živé vysílání
    is_archive = epgId is not None and channel['timeshift'] == True and not fromstart and (program is None or program['end'] <= time.time())
    set_stream_properties(list_item, archive=is_archive, fromstart=fromstart)
    xbmcplugin.setResolvedUrl(int(sys.argv[1]), True, list_item)

def play_recording(recordId):
    """Ošetřuje spuštění nahrávky"""
    data = call_api(api='record-timeshift', data={'format': 'm3u8', 'quality': '40', 'capabilities': stream_caps, 'recordId': recordId, 'PHPSESSID': Session().sessionid})
    if 'err' in data or data.get('status', 0) != 1:
        display_message(xbmcaddon.Addon().getLocalizedString(30095))
        xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
        return
    list_item = xbmcgui.ListItem(path=data['url'])
    set_stream_properties(list_item, archive=True)
    xbmcplugin.setResolvedUrl(int(sys.argv[1]), True, list_item)

def play_catchup(id, start_ts, end_ts):
    """Ošetřuje spuštění catchupu"""
    start_ts, end_ts = int(start_ts), int(end_ts)
    den = datetime.fromtimestamp(start_ts).strftime('%Y-%m-%d')
    epg = get_epg_date(channelKey=id, date=den)
    item = epg.get(start_ts)
    channels_list = Channels().get_channels_list()
    if channels_list[id]['timeshift'] == False:
        play_stream(channelKey=id, epgId=None)
        return
    if item: # pokud se najde pořad v EPG, pustí se catchup, jinak jako fallback živé vysílání
        if item['end'] > (time.time() - 10):
            play_stream(channelKey=id, epgId=item['epgId'], fromstart=True)
        elif item['end'] > time.time() - channels_list[id].get('timeshiftDuration', 7*60*60*24):
            play_stream(channelKey=id, epgId=item['epgId'])
        else:
            display_message(xbmcaddon.Addon().getLocalizedString(30096))
            xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
    else:
        play_stream(channelKey=id, epgId=None)

def play_vod_stream(id):
    """Přehrávní VOD streamu"""
    variables = {'id': id, 'quality': 40, 'format': 'm3u8', 'capabilities': 'h265,adaptive', 'drmType': '', 'overrun': True}
    data = call_graphql(operationName='StreamQuery', variables=variables, PHPSESSID=Session().sessionid)
    url = ((data or {}).get('stream') or {}).get('url')
    if not url:
        display_message(xbmcaddon.Addon().getLocalizedString(30095))
        xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
        return
    list_item = xbmcgui.ListItem(path=url)
    prop = list_item.setProperty
    prop('inputstream', 'inputstream.adaptive')
    if kodi_version < 21: # od Kodi 21 deprecated, typ manifestu se detekuje automaticky
        prop('inputstream.adaptive.manifest_type', 'hls')
    list_item.setMimeType('application/vnd.apple.mpegurl')
    list_item.setContentLookup(False)
    xbmcplugin.setResolvedUrl(int(sys.argv[1]), True, list_item)
