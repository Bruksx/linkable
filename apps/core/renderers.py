from rest_framework import renderers
import json


class CustomRenderer(renderers.JSONRenderer):
    charset = 'utf-8'
    
    def render(self, data, accepted_media_type=None, renderer_context=None):
        code = renderer_context['response'].status_code
        if isinstance(data, dict) and data.get('detail'):
            return super().render({
                'code': code,
                'data': None,
                'message': data['detail']
            }, accepted_media_type, renderer_context)

        response = {
            'code': code,
            'message': '',
            'data': data,
        }

        return json.dumps(response)