# -*- coding: utf-8 -*-
import sys
import xbmcgui
import xbmcplugin
import xbmcaddon

from resources.lib.utils import get_url

def list_settings(label):
    """Menu Nastavení SledováníTV"""
    addon = xbmcaddon.Addon()
    handle = int(sys.argv[1])
    xbmcplugin.setPluginCategory(handle, label)
    menu_items = [
        (addon.getLocalizedString(30090), 'manage_channels', True),
        (addon.getLocalizedString(30091), 'list_profiles', True),
        (addon.getLocalizedString(30092), 'list_devices', True),
        (addon.getLocalizedString(30093), 'addon_settings', False)
    ]
    for item_label, action, is_folder in menu_items:
        list_item = xbmcgui.ListItem(label=item_label)
        url = get_url(action=action, label=item_label)
        xbmcplugin.addDirectoryItem(handle, url, list_item, is_folder)
    xbmcplugin.endOfDirectory(handle)
