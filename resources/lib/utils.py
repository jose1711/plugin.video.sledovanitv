# -*- coding: utf-8 -*-
import sys
import os
import xbmc
import xbmcaddon
import xbmcgui
import uuid
import re
from resources.lib.provider import account_key, data_directory, is_tfm

from xbmcvfs import translatePath

from datetime import datetime
from urllib.parse import urlencode
import json

plugin_id = 'plugin.video.sledovanitv'
addon = xbmcaddon.Addon()
day_translation = {'1' : addon.getLocalizedString(30097), '2' : addon.getLocalizedString(30098), '3' : addon.getLocalizedString(30099), '4' : addon.getLocalizedString(30100), '5' : addon.getLocalizedString(30101), '6' : addon.getLocalizedString(30102), '0' : addon.getLocalizedString(30103)}  
day_translation_short = {'1' : addon.getLocalizedString(30104), '2' : addon.getLocalizedString(30105), '3' : addon.getLocalizedString(30106), '4' : addon.getLocalizedString(30107), '5' : addon.getLocalizedString(30108), '6' : addon.getLocalizedString(30109), '0' : addon.getLocalizedString(30110)}  
stream_caps = 'h265,adaptive2,vast,clientvast,webvtt'

_url = sys.argv[0]

def check_settings():
    """Kontroluje jestli jsou vyplněné přihlašovací údaje v nastavení doplňku"""    
    migrate_channel_numbers()
    if not is_tfm() and not addon.getSetting('deviceid'):
        addon.setSetting('deviceid', str(uuid.uuid4()))
    if not addon.getSetting(account_key('username')) or not addon.getSetting(account_key('password')):
        display_message(addon.getLocalizedString(30111))
        sys.exit()

def get_url(**kwargs):
    """Formátování URL pro listitem"""
    return '{0}?{1}'.format(_url, urlencode(kwargs))

def get_kodi_version():
    """Vrací major verzi Kodi"""
    return int(xbmc.getInfoLabel('System.BuildVersion').split('.')[0])

# kod od listenera
def getNumbers(txt):
    newstr = ''.join((ch if ch in '0123456789' else ' ') for ch in txt)
    return [int(i) for i in newstr.split()]

def formatnum(num):
    num = str(num)
    return num if len(num) == 2 else '0' + num

def parsedatetime(_short, _long):
    ix = _short.find(' ')
    lnums = getNumbers(_long)
    snums = getNumbers(_short[:ix])
    year = max(lnums)
    day = min(lnums)
    snums.remove(day)
    day = formatnum(day)
    month = formatnum(min(snums))
    day_formated = '%s.%s.%i' % (day, month, year)
    time_formated = parsetime(_short[ix + 1:])
    return '%s %s' % (day_formated, time_formated)

def parsetime(txt):
    merid = xbmc.getRegion('meridiem')
    h, m = getNumbers(txt)
    if merid.__len__() > 2:
        AM, PM = merid.split('/')
        if txt.endswith(AM) and h == 12:
            h = 0
        elif txt.endswith(PM) and h < 12:
            h += 12
    return '%02d:%02d' % (h, m)

def replace_by_html_entity(string):
    """Nahrazuje problémové znaky html entitami """ 
    return string.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace("'","&apos;").replace('"',"&quot;")

def migrate_channel_numbers():
    """Změna hodnoty channel_numbers v nastavení ze stringu na index"""
    CHANNEL_NUMBERS_LEGACY = {'nezobrazovat': 0, 'číslo kanálu': 1, 'pořadové číslo': 2}
    filename = os.path.join(translatePath(addon.getAddonInfo('profile')), 'settings.xml')
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            match = re.search(r'<setting id="channel_numbers"[^>]*>([^<]*)</setting>', f.read())
    except (IOError, OSError):
        return
    if match and not match.group(1).strip().isdigit():
        addon.setSettingInt('channel_numbers', CHANNEL_NUMBERS_LEGACY.get(match.group(1).strip().lower(), 0))

def get_channel_numbers_mode():
    """Vrací způsob zobrazení čísel kanálů: 'number', 'order' nebo '' (nezobrazovat)"""
    channel_numbers = {'1': 'number', '2': 'order'}
    return channel_numbers.get(addon.getSetting('channel_numbers').strip(), '')

def get_color():
    """Vrací barvu z nastavení"""
    settings_color = addon.getSetting('label_color_live')
    if len(settings_color) > 2 and settings_color.find(']') > 1:
        color = settings_color[1:settings_color.find(']')].replace('COLOR ','')
        return color
    else:
        return ''

def get_label_color(label, color):
    """Nastaví barvu labelu""" 
    return f"[COLOR {color}]{label}[/COLOR]" if color else label

def log_to_file(type, message):
    """Logování do samostatného souboru""" 
    addon_userdata_dir = translatePath(addon.getAddonInfo('profile'))
    filename = os.path.join(addon_userdata_dir, 'log.txt')
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        with open(filename, 'a', encoding='utf-8') as f:
            f.write(f"{timestamp} {type} > {message}\n")
    except IOError:
        pass

def is_json_string(string):
    """Vrací True pokud má string json formát""" 
    try:
        json.loads(string)
    except ValueError as e:
        return False
    return True    

def get_config_value(setting):
    """Načtení proměnné z nastavení""" 
    addon = xbmcaddon.Addon()
    return addon.getSetting(setting)

def log_message(message):
    """Logování do Kodi.log"""
    xbmc.log('SledováníTV > ' + message) 

def display_message(message, message_type = 'error'):
    """Zobrazení notifikace """
    if message_type == 'info':
        message_type = xbmcgui.NOTIFICATION_INFO
    else:
        message_type = xbmcgui.NOTIFICATION_ERROR
    xbmcgui.Dialog().notification('SledováníTV', message, message_type, 3000)

def display_dialog_yn(heading, message):
    """Zobrazení yes/no dialogu"""
    return xbmcgui.Dialog().yesno(heading, message)  

def display_dialog_pin():
    """Zobrazení dialogu pro zadání PINu"""
    return xbmcgui.Dialog().numeric(type=0, heading='Zadejte PIN', bHiddenInput=True)

class Settings:
    def __init__(self):
        self.addon = xbmcaddon.Addon()
        self.addon_userdata_dir = data_directory()

    @property
    def is_settings_ok(self):
        """Kontroluje nastavení doplňku"""
        if not self.addon.getSetting(account_key('username')) or not self.addon.getSetting(account_key('password')):
            display_message(addon.getLocalizedString(30112))
            return False
        return True

    def _get_path(self, filename):
        """Sestaví cestu k souboru"""
        return os.path.join(self.addon_userdata_dir, filename)

    def save_json_data(self, file_info, data):
        """Uloží json data do souboru"""
        if not self.is_settings_ok:
            return
        filename = self._get_path(file_info['filename'])
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write('%s\n' % data)
        except (IOError, OSError) as e:
            display_message(f"Chyba uložení {file_info.get('description', '')}")

    def load_json_data(self, file_info):
        """Načte data ze souboru. Vrací None, pokud soubor neexistuje nebo nejde načíst"""
        if not self.is_settings_ok:
            return None
        filename = self._get_path(file_info['filename'])
        if not os.path.exists(filename):
            return None
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except (IOError, OSError):
            return None

    def reset_json_data(self, file_info):
        """Smaže soubor s json daty"""
        filename = self._get_path(file_info['filename'])
        try:
            if os.path.exists(filename):
                os.remove(filename)
        except (IOError, OSError):
            pass
