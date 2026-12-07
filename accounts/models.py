from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import RegexValidator


class User(AbstractUser):
    class Role(models.TextChoices):
        LEADER = "LEADER", "Team Leader"
        MEMBER = "MEMBER", "Member"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    contact_number = models.CharField(
        max_length=20, blank=True,
        validators=[RegexValidator(r"^\+?\d{7,15}$", "Enter a valid contact number (7 to 15 digits, optional +).")],
    )
    profile_photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)

    def __str__(self):
        return self.username