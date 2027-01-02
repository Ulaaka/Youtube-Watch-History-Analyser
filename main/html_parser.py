import asyncio, logging, os, re
from urllib.parse import urlparse, parse_qs

from bs4 import BeautifulSoup
from main.requests import Requests
from main.timestamps import parse_timestamp
from queries.base_queries import BaseQueries

category_mapping = {
    '1': 'Film & Animation', 
    '2': 'Autos & Vehicles',
    '10': 'Music',
    '15': 'Pets & Animals',
    '17': 'Sports',
    '18': 'Short Movies',
    '19': 'Travel & Events',
    '20': 'Gaming',
    '21': 'Videoblogging',
    '22': 'People & Blogs',
    '23': 'Comedy',
    '24': 'Entertainment',
    '25': 'News & Politics',
    '26': 'Howto & Style', 
    '27': 'Education', 
    '28': 'Science & Technology',
    '30': 'Movies', 
    '31': 'Anime/Animation', 
    '32': 'Action/Adventure', 
    '33': 'Classics', 
    '34': 'Comedy', 
    '35': 'Documentary', 
    '36': 'Drama', 
    '37': 'Family', 
    '38': 'Foreign', 
    '39': 'Horror', 
    '40': 'Sci-Fi/Fantasy', 
    '41': 'Thriller', 
    '42': 'Shorts', 
    '43': 'Shows', 
    '44': 'Trailers'
}

region_codes_list = [
    'AE', 'BH', 'DZ', 'EG', 'IQ', 'JO', 'KW', 
    'LB', 'LY', 'MA', 'OM', 'QA', 'SA', 'TN', 
    'YE', 'AZ', 'BY', 'BG', 'BD', 'BA', 'CZ', 
    'DK', 'AT', 'CH', 'DE', 'GR', 'AU', 'BE', 
    'CA', 'GB', 'GH', 'IE', 'IL', 'IN', 'JM', 
    'KE', 'MT', 'NG', 'NZ', 'SG', 'UG', 'US', 
    'ZA', 'ZW', 'AR', 'BO', 'CL', 'CO', 'CR', 
    'DO', 'EC', 'ES', 'GT', 'HN', 'MX', 'NI', 
    'PA', 'PE', 'PR', 'PY', 'SV', 'UY', 'VE', 
    'EE', 'FI', 'PH', 'FR', 'SN', 'HR', 'HU', 
    'AM', 'ID', 'IS', 'IT', 'JP', 'GE', 'KZ', 
    'KR', 'LU', 'LA', 'LT', 'LV', 'MK', 'MY', 
    'NO', 'NP', 'NL', 'PL', 'BR', 'PT', 'MD', 
    'RO', 'RU', 'LK', 'SK', 'SI', 'ME', 'RS', 
    'SE', 'TZ', 'TH', 'TR', 'UA', 'PK', 'VN', 
    'HK', 'TW', 'CY', 'KH', 'LI', 'PG']

class HTML_Parser:

    def __init__(self, html_text, db, user_id):
        self.soup = BeautifulSoup(html_text, "lxml")
        self.user_id = user_id
        self.queries = BaseQueries(db, user_id)

    def html_parser(self):
        """
        Returns one row per watch event. The videos cache only decides which
        videos need an API call, never which events are kept.
        """
        matches = self.soup.find_all("div", class_="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp")
        events = self.extract_info(matches)
        ids = [self.video_id(event[0]) for event in events]
        details = self.video_details(list(dict.fromkeys(ids)))

        unavailable = ("unavailable", "unavailable", -1)
        return [
            (self.user_id, url, name, *details.get(video_id, unavailable), channel_url, channel_name, timestamp, utc)
            for video_id, (url, name, channel_url, channel_name, timestamp, utc) in zip(ids, events)
        ]

    def video_details(self, video_ids):
        """
        Maps video id to (type, category, length in minutes), calling the API only for uncached ids
        """
        details = self.queries.cached_videos(video_ids)
        missing = [video_id for video_id in video_ids if video_id not in details]
        if not missing:
            return details

        fetched = asyncio.run(Requests().find_duration_video(missing))
        new = {}
        for video_id, (seconds, category) in fetched.items():
            length = -1 if seconds is None else round(seconds / 60 * 2) / 2
            new[video_id] = (self.define_type(seconds), self.category_mapper(category), length)

        self.queries.insert_videos([(video_id, *row) for video_id, row in new.items()])
        return {**details, **new}

    def video_id(self, url):
        return parse_qs(urlparse(url).query).get("v", [url])[0]

    def extract_info(self, section_list):
        return_list = []
        unreadable = 0
        for i in section_list:

            if i.find(string=lambda t: t and t.strip().startswith("Details:")):
                continue

            sub_content = i.find("div", "content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1")

            if sub_content is None:
                unreadable += 1
                continue

            # find the links (should be 2)
            matches = sub_content.find_all("a")

            if (len(matches)) < 2:
                continue

            # find the link, and title for both video and channel
            video_link = matches[0].get("href", "")
            video_name = matches[0].get_text(strip=True)
            channel_link = matches[1].get("href")
            channel_name = matches[1].get_text(strip=True)

            # the timestamp
            if not self.video_authenticator(video_link):
                continue

            try:
                timestamp, utc = parse_timestamp(list(sub_content.stripped_strings)[-1])
            except (ValueError, OverflowError):
                unreadable += 1
                continue

            return_list.append([video_link, video_name, channel_link, channel_name, timestamp, utc])

        logging.info("parsed %d watch events, %d unreadable", len(return_list), unreadable)
        return return_list

    def video_authenticator(self, url):
        match = re.search(r"(?:https?://)?(?:www\.)?youtube\.com/([^/?#]+)", url)
        if match:
            if match.group(1) == "watch":
                return True

        return False

    def define_type(self, seconds):
        if seconds is None:
            return "unknown"
        elif seconds <= 180:
            return "reel"
        else:
            return "video"

    def category_mapper(self, categoryID):
        """
        Maps the category id of video to its descriptiosn

        input: category ID
        param: mapped description
        """
        try:
            return category_mapping[categoryID]
        except:
            return "could not be identified"


    def html_chunker(self, size = 1000000):
        """
        Slice large html file into smaller chunks for testing
        """
        chunk = str(self.soup)[: size]
        with open(os.path.join("data_folder", "watch-history.html"), "w", encoding="utf-8") as f:
            f.write(chunk)
