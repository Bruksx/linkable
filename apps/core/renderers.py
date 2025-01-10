from rest_framework import renderers
import json


class CustomRenderer(renderers.JSONRenderer):
    charset = 'utf-8'
    
    def render(self, data, accepted_media_type=None, renderer_context=None):
        message = ""
        code = renderer_context['response'].status_code
        if isinstance(data, dict) and "non_field_errors" in data:
            # Extract the first non_field_error
            non_field_errors = data["non_field_errors"]
            if isinstance(non_field_errors, list) and non_field_errors:
                # Add the first error to the `message` field
                message = non_field_errors[0]
        details = data.get("details")
        detail = data.get("detail")
        if isinstance(data, dict) and (detail or details):
            return super().render({
                'code': code,
                'data': None,
                'message': details if details else detail
            }, accepted_media_type, renderer_context)

        response = {
            'code': code,
            'message': message,
            'data': data,
        }

        return json.dumps(response)