from django.contrib import admin

from unicef_api_gateway_sync.admin import ApiGatewayLoggerAdmin

from .models import ApiGatewayLog

admin.site.register(ApiGatewayLog, ApiGatewayLoggerAdmin)
