import os
import requests
from io import BytesIO
from PIL import Image
from django.core.files.base import ContentFile
from backlinks.models import Website

def download_favicon(website_url):
    try:
        # Construct the favicon URL
        favicon_url = f"{website_url.rstrip('/')}/favicon.ico"
        
        # Fetch the favicon
        response = requests.get(favicon_url, timeout=10)
        if response.status_code == 200:
            # Validate that it's an image
            content_type = response.headers.get('content-type', '')
            if 'image' not in content_type:
                print(f"Invalid favicon at {favicon_url}")
                return None

            # Save the image to the model
            favicon_data = BytesIO(response.content)
            image = Image.open(favicon_data)
            image_format = image.format.lower()  # Determine format (e.g., 'ico', 'png')

            # Save the favicon to the model
            website_favicon = WebsiteFavicon(website_url=website_url)
            filename = f"{os.path.basename(website_url)}_favicon.{image_format}"
            website_favicon.favicon.save(filename, ContentFile(response.content))
            website_favicon.save()
            print(f"Favicon saved for {website_url}")
            return website_favicon
        else:
            print(f"Failed to fetch favicon from {favicon_url}: {response.status_code}")
    except Exception as e:
        print(f"Error downloading favicon for {website_url}: {e}")
    return None
