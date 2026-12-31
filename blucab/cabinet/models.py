from django.contrib.auth.models import User
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserCabinet(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="usercabinetlist",
        verbose_name=_("User"),
    )
    name = models.CharField(
        max_length=100, blank=False, null=True, verbose_name=_("Cabinet Name")
    )

    class Meta:
        unique_together = (
            "user",
            "name",
        )
        verbose_name = _("Cabinet")
        verbose_name_plural = _("Cabinets")

    def __str__(self):
        return self.name


class CabinetShelf(models.Model):
    cabinet = models.ForeignKey(
        UserCabinet,
        on_delete=models.CASCADE,
        related_name="shelves",
        verbose_name=_("Cabinet"),
    )
    name = models.CharField(
        max_length=100,
        blank=False,
        verbose_name=_("Shelf Name"),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cabinet", "name"],
                name="unique_cabinet_shelf_name",
            )
        ]
        ordering = ["name"]
        verbose_name = _("Shelf")
        verbose_name_plural = _("Shelves")

    def __str__(self):
        return self.name
