from selenium import webdriver
from backlinks.models import AISearch
from io import BytesIO
from PIL import Image
from django.core.files.base import ContentFile


def save_screenshot(ai_search_uid):
    ai_search = AISearch.objects.filter(uid=ai_search_uid).first()
    driver = webdriver.Chrome()
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument('--no-sandbox')
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    driver.get(ai_search.page_url)
    driver.implicitly_wait(10)
    screenshot = driver.get_screenshot_as_png()
    """stream = BytesIO(screenshot)
    image = Image.open(stream)"""
    ai_search.screenshot = ContentFile(screenshot, name="screenshot.png")
    ai_search.save()
    driver.close()
    return True