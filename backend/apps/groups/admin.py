from django.contrib import admin
from .models import *


admin.site.register(Group)
admin.site.register(Participant)
admin.site.register(Invitation)
admin.site.register(GroupEvent)