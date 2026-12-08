"""Views modulares da aplicação."""
from ui.views.base_view import BaseView
from ui.views.boot_view import BootView
from ui.views.build_view import BuildView
from ui.views.dashboard_view import DashboardView
from ui.views.extractor_view import ExtractorView
from ui.views.files_view import FilesExplorerView, FilesGroupView
from ui.views.firmware_view import FirmwareView
from ui.views.group_views import CompileGroupView, ModifyGroupView
from ui.views.modern_dashboard_view import ModernDashboardView
from ui.views.mods_view import ModsView
from ui.views.patching_view import PatchingView
from ui.views.partitions_view import PartitionsView, SuperView
from ui.views.scripts_view import ScriptsView
from ui.views.settings_view import SettingsView
from ui.views.tweaks_view import TweaksView

__all__ = [
    "BaseView",
    "DashboardView",
    "ModernDashboardView",
    "FirmwareView",
    "ModsView",
    "ModifyGroupView",
    "CompileGroupView",
    "ExtractorView",
    "FilesExplorerView",
    "FilesGroupView",
    "PartitionsView",
    "SuperView",
    "BootView",
    "TweaksView",
    "PatchingView",
    "BuildView",
    "SettingsView",
    "ScriptsView",
]
