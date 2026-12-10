from rest_framework.exceptions import APIException


class AdminActionConflict(APIException):
    status_code = 409
    default_detail = "Адміністративну дію неможливо виконати в поточному стані."
    default_code = "admin_action_conflict"
