import requests, asyncio, aiohttp, logging, re
from decouple import config

class Requests:

    """
    Contains request functions
    """

    def __init__(self):
        """
        Constructor for urls
        """

        self.urls ={
            'video': 'https://www.googleapis.com/youtube/v3/videos',
            'category' : 'https://www.googleapis.com/youtube/v3/videoCategories',
            'region' : "https://www.googleapis.com/youtube/v3/i18nRegions"
        }

    async def get_json(self, session, params, attempts=3):
        """
        Retries timeouts, connection errors, rate limits and server errors with backoff
        """
        headers = {"X-Goog-Api-Key": config('YOUTUBE_API')}
        for attempt in range(1, attempts + 1):
            try:
                async with session.get(self.urls['video'], params=params, headers=headers) as response:
                    response.raise_for_status()
                    return await response.json()
            except (aiohttp.ClientError, asyncio.TimeoutError) as error:
                status = getattr(error, "status", None)
                if attempt == attempts or (status and status < 500 and status != 429):
                    raise
                logging.warning("YouTube API attempt %d failed (%s %s)", attempt, type(error).__name__, status)
                await asyncio.sleep(2 ** attempt)

    async def find_duration_video(self, video_ids):
        """
        based on these links:
        https://dev.to/ashutoshsarangi/aiohttp-asyncio-vs-requests-comparing-python-http-libraries-46j9

        https://www.geeksforgeeks.org/python/asynchronous-http-requests-with-python/

        -- reduced time spent by approximately 20% on top of using batch id technique
        """
        sem = asyncio.Semaphore(10)

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:

            async def fetch_one(chunk):
                params = {
                    "part": "snippet,contentDetails",
                    "id": ",".join(chunk),
                    "regionCode": "GB",
                    "fields": "items(id,snippet/categoryId,contentDetails/duration)"
                }
                async with sem:
                    return await self.get_json(session, params)

            responses = await asyncio.gather(*(fetch_one(chunk) for chunk in [video_ids[i:i + 50] for i in range(0, len(video_ids), 50)]))

        result = {
            item["id"]: [
                self.duration_converter(item["contentDetails"]["duration"]),
                item["snippet"]["categoryId"],
            ]
            for data in responses
            for item in data.get("items", [])
        }
        return result

    def map_category_numbers(self):
        """
        Return dic containing category id corresponding to their names
        """
        param = {
            "part": "snippet",
            "regionCode": "GB",
            "key": config('YOUTUBE_API')
        }

        response = requests.get(self.urls['category'], params=param)
        data = response.json()

        return {
            item["id"]: item["snippet"]["title"]
            for item in data.get("items", [])
        }

    def regionCodes_search(self):
        """
        Returns ids of the regions
        """
        params = {
            "part": "snippet",
            "key": config('YOUTUBE_API')
        }
        response = requests.get(self.urls['region'], params=params)
        data = response.json()
        return [item["id"] for item in data["items"]]

    def duration_converter(self, duration):
        """
        ISO 8601 duration to seconds, None if unknown (e.g. live streams report P0D)
        """
        match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", duration or "")
        if not match:
            return None

        days, hours, minutes, seconds = (int(g or 0) for g in match.groups())
        return days * 86400 + hours * 3600 + minutes * 60 + seconds or None
