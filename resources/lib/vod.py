# -*- coding: utf-8 -*-
import sys
import time
import xbmc
import xbmcgui
import xbmcplugin
import xbmcaddon

from resources.lib.session import Session
from resources.lib.api import call_graphql
from resources.lib.epg import epg_listitem
from resources.lib.utils import get_url, display_message, day_translation_short, plugin_id
from datetime import datetime
from urllib.parse import quote

def add_vod_item(_handle, node, label, series=False):
    """Přidá do výpisu položku VOD (film, epizodu nebo seriál)"""
    addon = xbmcaddon.Addon()
    show_meta = node.get('showMeta') or {}
    genres = [genre['title'] for genre in ((show_meta.get('genres') or {}).get('nodes') or []) if genre.get('title')]
    start, end = node.get('start'), node.get('end')
    item_data = {'title': node['title'], 'description': node.get('description', ''), 'year': show_meta.get('year') or '', 'duration': show_meta.get('duration'), 'genres': genres, 'poster': (node.get('poster') or {}).get('url', ''), 'backdrop': (node.get('backdrop') or {}).get('url', '')}
    if node.get('type') == 'channelEvent' and start and node.get('channel'): # pořad z TV vysílání
        channel_name = node['channel'].get('title') or node['channel']['id']
        dt_start = datetime.fromtimestamp(start)
        item_data['title'] = f"{node['title']} | {channel_name} | {day_translation_short[dt_start.strftime('%w')]} {dt_start.strftime('%d.%m. %H:%M')}"
    list_item = xbmcgui.ListItem(label=item_data['title'])
    list_item = epg_listitem(list_item=list_item, epg=item_data, icon=None)
    action_ids = [action.get('id') for action in node.get('actions') or []]
    menus = [] # kontextové menu
    if 'unbookmark' in action_ids:
        menus.append((addon.getLocalizedString(30306), f"RunPlugin(plugin://{plugin_id}?action=content_action&id={quote(node['id'], safe='')}&name=unbookmark)"))
    elif 'bookmark' in action_ids:
        menus.append((addon.getLocalizedString(30305), f"RunPlugin(plugin://{plugin_id}?action=content_action&id={quote(node['id'], safe='')}&name=bookmark)"))
    if series:
        url = get_url(action='list_series', id = node['id'], label=label + '/' + node['title'])
        list_item.addContextMenuItems(menus)
        xbmcplugin.addDirectoryItem(_handle, url, list_item, True)
    elif node.get('type') == 'channelEvent':
        channel_key = ((node.get('channel') or {}).get('id') or '').replace('channel:', '', 1)
        epg_id = node['id'].replace('channelEvent:', '', 1)
        now_ts = int(time.time())
        if not channel_key or not start or start > now_ts: # pořad ještě nezačal
            list_item.setLabel(f"[COLOR gray]{item_data['title']}[/COLOR]")
            list_item.setProperty('IsPlayable', 'false')
            menus.insert(0, (addon.getLocalizedString(30010), f"RunPlugin(plugin://{plugin_id}?action=add_recording&epgId={quote(epg_id, safe='')})"))
            list_item.addContextMenuItems(menus)
            xbmcplugin.addDirectoryItem(_handle, get_url(action='play_future', epgId=epg_id), list_item, False)
        else:
            list_item.setContentLookup(False)
            list_item.setProperty('IsPlayable', 'true')
            params = {'action': 'play_stream', 'channelKey': channel_key, 'epgId': epg_id}
            if end and end > now_ts - 10: # pořad právě běží - přehraje se od začátku
                params['fromstart'] = 1
            list_item.addContextMenuItems(menus)
            xbmcplugin.addDirectoryItem(_handle, get_url(**params), list_item, False)
    else:
        list_item.setContentLookup(False)
        list_item.setProperty('IsPlayable', 'true')
        url = get_url(action='play_vod_stream', id = node['id'])
        list_item.addContextMenuItems(menus)
        xbmcplugin.addDirectoryItem(_handle, url, list_item, False)

def list_categories(label, catalog='vod'):
    """Seznam kategorií (videotéka nebo TV tipy)"""
    _handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    xbmcplugin.setPluginCategory(_handle, label)
    data = call_graphql(operationName='VodCategories', variables={'id': catalog}, PHPSESSID=Session().sessionid)
    if data is None:
        display_message(xbmcaddon.Addon().getLocalizedString(30113))
        xbmcplugin.endOfDirectory(_handle, succeeded=False)
        return
    for node in (data.get('subItems') or {}).get('nodes') or []:
        if node['id'] == 'favoriteChannels': # kanály se v seznamu pořadů nezobrazují
            continue
        list_item = xbmcgui.ListItem(label=node['title'].strip())
        url = get_url(action='list_category', id=node['id'], label=label + '/' + node['title'])
        xbmcplugin.addDirectoryItem(_handle, url, list_item, True)
    xbmcplugin.endOfDirectory(_handle, cacheToDisc=True)

def list_category(id, label):
    """Obsah kategorie"""
    _handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    xbmcplugin.setPluginCategory(_handle, label)
    xbmcplugin.setContent(_handle, 'tvshows')
    variables = {'categoryId': id, 'offset': 0, 'limit': 200, 'posterSize': 512, 'backdropSize': 1280}
    data = call_graphql(operationName='Category', variables=variables, PHPSESSID=Session().sessionid)
    if data is None:
        display_message(xbmcaddon.Addon().getLocalizedString(30113))
        xbmcplugin.endOfDirectory(_handle, succeeded=False)
        return
    for node in (data.get('subItems') or {}).get('nodes') or []:
        if node['view'] == 'SERIES':
            add_vod_item(_handle, node, label, series=True)
        else:
            add_vod_item(_handle, node, label)
    xbmcplugin.endOfDirectory(_handle, cacheToDisc=True)

def list_series(id, label):
    """Epizody seriálu"""
    _handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    xbmcplugin.setPluginCategory(_handle, label)
    xbmcplugin.setContent(_handle, 'tvshows')
    variables = {'id': id, 'posterSize': 512, 'backdropSize': 1280}
    data = call_graphql(operationName='EpisodeItems', variables=variables, PHPSESSID=Session().sessionid)
    if data is None:
        display_message(xbmcaddon.Addon().getLocalizedString(30113))
        xbmcplugin.endOfDirectory(_handle, succeeded=False)
        return
    for serie in (data.get('subItems') or {}).get('nodes') or []:
        for node in serie.get('subItems', {}).get('nodes', {}):
            add_vod_item(_handle, node, label)
    xbmcplugin.endOfDirectory(_handle, cacheToDisc=True)

def content_action(id, name):
    """Provede akci nad obsahem (přidání/odebrání z oblíbených)"""
    addon = xbmcaddon.Addon()
    data = call_graphql(operationName='DoAction', variables={'id': id, 'action': name}, PHPSESSID=Session().sessionid)
    if data is None or not data.get('success'):
        display_message(addon.getLocalizedString(30309))
        return
    display_message(addon.getLocalizedString(30307) if name == 'bookmark' else addon.getLocalizedString(30308), 'info')
    xbmc.executebuiltin('Container.Refresh')
