from django.urls import path
from .views import upload_file, query_area

urlpatterns = [
    path('upload/', upload_file, name='upload_file'),
    path('query/', query_area, name='query_area'),
]