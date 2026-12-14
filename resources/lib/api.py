# -*- coding: utf-8 -*-
import xbmcaddon
from resources.lib.provider import is_tfm

from urllib.request import urlopen, Request
from urllib.parse import quote, urlencode
import json
import re

from resources.lib.utils import log_message

HEADERS = {'User-Agent': 'Dalvik/2.1.0', 'Content-Type': 'application/json'}
API_URL = 'https://api.sledovanitv.cz/api/'
GRAPHQL = {
    'VodCategories': 'query VodCategories($id: ID!) { content(id: $id) { id subItems { __typename ... on ContentList { nodes { id title } } } } }',
    'Category': 'query Category($categoryId: ID!, $offset: Int, $limit: Int, $posterSize: Int!, $backdropSize: Int!) { content(id: $categoryId) { id title type subItems(offset: $offset, limit: $limit) { __typename ... on ContentList { pageInfo { offset hasNextPage } nodes { __typename id type view title description actions { id } poster(format: {size: $posterSize}) { url } backdrop(format: {size: $backdropSize}) { url } availability { accessFrom accessTo accessProblem } adultRating { age requiresUnlock } ... on IShow { showMeta { year duration genres { nodes { id title } } } } ... on ChannelEvent { start end channel { id title } } } } } } }',
    'StreamQuery': 'query StreamQuery($id: ID!, $quality: Int!, $format: String!, $capabilities: String!, $drmType: String!, $overrun: Boolean!) { content(id: $id) { __typename id ... on IPlayable { stream(ops: {quality: $quality format: $format capabilities: $capabilities drmType: $drmType overrun: $overrun}) { __typename ... on StorageStream { url audioLangs { code } timedataUrl vastUrl drmSystemID duration } } } } }',
    'EpisodeItems': 'query EpisodeItems($id: ID!, $posterSize: Int!, $backdropSize: Int!) { content(id: $id) { id title subItems { nodes { id title subItems { __typename ... on ContentList { nodes { __typename id type view title description actions { id } poster(format: {size: $posterSize}) { url } backdrop(format: {size: $backdropSize}) { url } availability { accessFrom accessTo accessProblem } adultRating { age requiresUnlock } ... on IShow { showMeta { duration shortTitle episodeNo seasonNo mdbTitleID } } ... on ChannelEvent { start end channel { id title } } } } } } } } }',
    'SeasonItem': 'query SeasonItem($id: ID!, $posterSize: Int!, $backdropSize: Int!) { content(id: $id) { __typename id title ... on IShow { showMeta { shortTitle } } subItems { __typename ... on ContentList { nodes { __typename id type view title description actions { id } poster(format: {size: $posterSize}) { url } backdrop(format: {size: $backdropSize}) { url } availability { accessFrom accessTo accessProblem } adultRating { age requiresUnlock } ... on IShow { showMeta { duration shortTitle episodeNo seasonNo mdbTitleID } } } } } } }',
    'DoAction': 'mutation DoAction($id: ID!, $action: String!) { doAction(contentID: $id, action: $action) { success } }',
    'SearchContent': 'query SearchContent($posterSize: Int!, $backdropSize: Int!, $quality: Int!, $capabilities: String!, $format: String!, $drmType: String!, $overrun: Boolean!, $offset: Int, $limit: Int, $text: String!) { searchContent(text: $text) { categories { id title subItems(offset: $offset, limit: $limit) { __typename ... on ContentList { nodes { __typename id type view title poster(format: {size: $posterSize}) { url } backdrop(format: {size: $backdropSize}) { url } availability { accessFrom accessTo accessProblem } ... on IShow { showMeta { duration } } ... on ChannelEvent { start end channel { id title } } ... on IRecording { recordingMeta { channel { id } obsolete_event { id } } } ... on IPlayable { stream(ops: {quality: $quality format: $format capabilities: $capabilities drmType: $drmType overrun: $overrun}) { __typename ... on StorageStream { position timeFrom timeTo duration drmSystemID } } } } } } } } }',
}

def call_api(api, data, method = 'GET', PHPSESSID = ''):
    """Volání API"""
    if api.startswith('https'):
        url = api
    else:
        url = ('https://itv.tfm.sk/api/' if is_tfm() else API_URL) + api
    addon = xbmcaddon.Addon()
    if data and method == 'GET':
        url = url + '?' + urlencode(data, quote_via=quote)
        data = None
    else:
        url = url + '?' + urlencode({'PHPSESSID': PHPSESSID}, quote_via=quote)
        data = json.dumps(data).encode('utf-8')
    request = Request(url=url, data=data, headers=HEADERS, method=method)
    if addon.getSetting('log_request') == 'true':
        log_message(re.sub(r'((?:PHPSESSID|password)=)[^&]+', r'\1*****', url))
    try:
        html = urlopen(request, timeout=30).read()
        if addon.getSetting('log_response') == 'true':
            if len(html) > 5000 and addon.getSetting('skip_long') == 'true':
                log_message(f"Odpověď obržena ({len(html)})")
            else:
                log_message(re.sub(r'("PHPSESSID"\s*:\s*")[^"]+', r'\1*****', str(html)))
        if html:
            data = json.loads(html)
            return data
        else:
            return {}
    except Exception as error:
        log_message(f"Chyba při volání API: {error}")
        return {'err': str(error) }

def call_graphql(operationName, variables, PHPSESSID):
    post = {'operationName': operationName, 'variables': variables, 'query': GRAPHQL[operationName]}
    data = call_api(api='graphql', data=post, method='POST', PHPSESSID=PHPSESSID)
    if 'data' not in data or data['data'] is None:
        return None
    for result in data['data']:
        return data['data'][result]
    return None
