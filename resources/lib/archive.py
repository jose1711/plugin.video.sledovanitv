# -*- coding: utf-8 -*-
import os
import sys
import xbmcgui
import xbmcplugin
import xbmcaddon

from datetime import date, datetime, timedelta

from resources.lib.utils import get_url, day_translation, day_translation_short, plugin_id, get_channel_numbers_mode
from resources.lib.channels import Channels 
from resources.lib.epg import epg_listitem, get_epg_date

if len(sys.argv) > 1:
    _handle = int(sys.argv[1])

def list_archive(label):
    """Seznam kanálů v archivu"""    
    addon = xbmcaddon.Addon()
    xbmcplugin.setPluginCategory(_handle, label)
    channels_list = Channels().get_channels_list('channel_number')
    channel_numbers = get_channel_numbers_mode()
    cnt = 0
    for number in sorted(channels_list.keys()):
        channel = channels_list[number]
        if channel.get('timeshift', True):
            cnt += 1
            if channel_numbers == 'number':
                channel_number = f"{number}. "
            elif channel_numbers == 'order':
                channel_number = f"{cnt}. "
            else:
                channel_number = ""
            list_item = xbmcgui.ListItem(label=f"{channel_number}{channel['name']}")
            list_item.setArt({'thumb': channel['logo'], 'icon': channel['logo']})
            url = get_url(action='list_archive_days', id=channel['id'], label=f"{label} / {channel['name']}")
            xbmcplugin.addDirectoryItem(_handle, url, list_item, True)
    xbmcplugin.endOfDirectory(_handle, cacheToDisc=False)

def get_archive_days(id):
    """Vrátí počet dnů zpět, pro které je dostupný timeshift"""
    channel = Channels().get_channels_list()[id]
    duration = channel.get('timeshiftDuration', 7*60*60*24)
    oldest = (datetime.now() - timedelta(seconds=duration)).date()
    return min((date.today() - oldest).days, 7)

def list_archive_days(id, label):
    """Výběr dne v archivu"""
    xbmcplugin.setPluginCategory(_handle, label)
    addon = xbmcaddon.Addon()
    today = date.today()
    archive_days = get_archive_days(id)
    for i in range(archive_days + 1):
        day = today - timedelta(days=i)
        day_idx = day.strftime('%w')
        if i == 0:
            den_label, den = addon.getLocalizedString(30007), addon.getLocalizedString(30007)
        elif i == 1:
            den_label, den = addon.getLocalizedString(30008), addon.getLocalizedString(30008)
        else:
            formatted_date = day.strftime('%d.%m.')
            den_label = f"{day_translation_short[day_idx]} {formatted_date}"
            den = f"{day_translation[day_idx]} {day.strftime('%d.%m.%Y')}"
        list_item = xbmcgui.ListItem(label=den)
        url = get_url(action='list_program', id=id, day_min=i, label=f"{label} / {den_label}")
        xbmcplugin.addDirectoryItem(_handle, url, list_item, True)
    xbmcplugin.endOfDirectory(_handle, cacheToDisc=False)

def list_program(id, day_min, label):
    """Výpis pořadů pro konkrétní kanál a den"""  
    addon = xbmcaddon.Addon()
    icons_dir = os.path.join(addon.getAddonInfo('path'), 'resources', 'images')
    label = label.replace('Archiv /', '')
    xbmcplugin.setPluginCategory(_handle, label)
    if addon.getSetting('default_tv_view') == 'false':
        xbmcplugin.setContent(_handle, 'tvshows')
    day_min = int(day_min)
    now_ts = int(datetime.now().timestamp())
    den = (date.today() - timedelta(days=day_min)).strftime('%Y-%m-%d')
    epg = get_epg_date(channelKey = id, date = den)
    duration = Channels().get_channels_list()[id].get('timeshiftDuration', 7*60*60*24)
    archive_days = get_archive_days(id)
    if day_min < archive_days:
        day = date.today() - timedelta(days=day_min + 1)
        den_label = f"{day_translation_short[day.strftime('%w')]} {day.strftime('%d.%m.')}"
        url = get_url(action='list_program', id=id, day_min=day_min + 1, label=f"{label.rsplit(' / ')[0]} / {den_label}")
        item = xbmcgui.ListItem(label=addon.getLocalizedString(30009))
        arrow = os.path.join(icons_dir, 'previous_arrow.png')
        item.setArt({'thumb': arrow, 'icon': arrow})
        xbmcplugin.addDirectoryItem(_handle, url, item, True)

    for start_ts in sorted(epg.keys()):
        item_data = epg[start_ts]
        dt_start = datetime.fromtimestamp(item_data['start'])
        dt_end = datetime.fromtimestamp(item_data['end'])
        # odfiltrovani polozek, ktere zacinaji nebo konci mimo zvoleny den, jsou v budoucnu, nebo uz nejsou dostupne pro prehrani
        if (dt_start.strftime('%Y-%m-%d') == den or dt_end.strftime('%Y-%m-%d') == den) and item_data['start'] < now_ts and item_data['end'] > now_ts - duration:
            item_label = (f"{day_translation_short[dt_start.strftime('%w')]} {dt_start.strftime('%d.%m. %H:%M')} - {dt_end.strftime('%H:%M')} | {item_data['title']}")
            list_item = xbmcgui.ListItem(label=item_label)
            list_item = epg_listitem(list_item=list_item, epg=item_data, icon=None)
            menus = [(addon.getLocalizedString(30010), f'RunPlugin(plugin://{plugin_id}?action=add_recording&epgId={item_data["epgId"]})')]
            list_item.addContextMenuItems(menus)
            list_item.setContentLookup(False)
            list_item.setProperty('IsPlayable', 'true')
            url = get_url(action='play_stream', channelKey = id, epgId = item_data['epgId'])
            xbmcplugin.addDirectoryItem(_handle, url, list_item, False)

    if day_min > 0:
        day = date.today() - timedelta(days=day_min - 1)
        den_label = f"{day_translation_short[day.strftime('%w')]} {day.strftime('%d.%m.')}"
        url = get_url(action='list_program', id=id, day_min=day_min - 1, label=f"{label.rsplit(' / ')[0]} / {den_label}")
        item = xbmcgui.ListItem(label=addon.getLocalizedString(30011))
        arrow = os.path.join(icons_dir, 'next_arrow.png')
        item.setArt({'thumb': arrow, 'icon': arrow})
        xbmcplugin.addDirectoryItem(_handle, url, item, True)
    xbmcplugin.endOfDirectory(_handle, updateListing=True, cacheToDisc=False)
