import base64
import uuid
from django.core.files.base import ContentFile


def convert_base64_to_content_file(image_string):
    name = str(uuid.uuid4()) 
    return ContentFile(base64.b64decode(image_string), name=name)