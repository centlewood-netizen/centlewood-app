from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    email = models.EmailField(unique=True)
    country_of_origin = models.CharField(max_length=2, blank=True, default='')
    date_of_birth = models.DateField(blank=True, null=True)
    profile_picture = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True,
    )
    accept_terms = models.BooleanField(default=False)
    google_account = models.BooleanField(default=False)
