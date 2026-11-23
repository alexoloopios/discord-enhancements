# Discord Enhancements Add-on for NVDA
# Global plugin — configuration registration and settings panel
#
# This global plugin:
#   1. Registers the [discordAddon] config spec section on load
#   2. Provides a SettingsPanel in NVDA Preferences for changing the
#      command prefix key and toggle options
#   3. Shows a conflict warning when the chosen prefix key is already
#      bound to another gesture

from logHandler import log
import config
import globalPluginHandler
import gui
from gui import guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
import inputCore
import wx


# ---------------------------------------------------------------------------
# Configuration specification
# ---------------------------------------------------------------------------

_CONFSPEC = {
	"commandPrefix": 'string(default="[")',
	"announceChatMessages": "boolean(default=True)",
	"announceMentionAlerts": "boolean(default=False)",
	"verbosityLevel": "integer(default=1, min=0, max=3)",
}

# Fallback defaults, mirrored from _CONFSPEC above.  They are used only if the
# [discordAddon] section cannot be read for some reason, so the settings panel
# never raises while the spec is being registered.
_DEFAULTS = {
	"commandPrefix": "[",
	"announceChatMessages": True,
	"announceMentionAlerts": False,
	"verbosityLevel": 1,
}


def _registerConfig():
	"""Merge the add-on's config spec into NVDA's global config."""
	try:
		config.conf.spec["discordAddon"] = _CONFSPEC
	except Exception:
		log.error("Failed to register discordAddon config spec", exc_info=True)


def _getConfig(key):
	"""Return a discordAddon setting, falling back to its default."""
	try:
		return config.conf["discordAddon"][key]
	except KeyError:
		return _DEFAULTS[key]


def _setConfig(key, value):
	"""Set a discordAddon setting."""
	config.conf["discordAddon"][key] = value


# Register the spec at module import time, before any app module or background
# thread can look up the section.  A lookup that happens before the spec exists
# caches a KeyError in config.conf's AggregatedSection, so all later reads of
# [discordAddon] keep raising even after the spec is added.
_registerConfig()


# ---------------------------------------------------------------------------
# Settings panel
# ---------------------------------------------------------------------------

class DiscordAddonSettingsPanel(SettingsPanel):
	"""NVDA settings panel for the Discord Enhancements add-on."""

	# Translators: title of the settings category in NVDA Preferences
	title = "Discord Enhancements"

	# Panel description shown at the top
	panelDescription = (
		"Configure the Discord Enhancements add-on.  "
		"Changes to the command prefix key take effect immediately."
	)

	def makeSettings(self, sizer):
		sHelper = guiHelper.BoxSizerHelper(self, sizer=sizer)

		# --- Command prefix key ---
		self.prefixEdit = sHelper.addLabeledControl(
			# Translators: label for the command prefix key field
			"Command &prefix key:",
			wx.TextCtrl,
		)
		self.prefixEdit.SetValue(_getConfig("commandPrefix"))
		self.prefixEdit.SetMaxLength(20)

		# --- Announce chat messages ---
		self.announceChatCheckBox = sHelper.addItem(
			wx.CheckBox(
				self,
				# Translators: label for the announce chat messages checkbox
				label="Announce incoming &chat messages",
			)
		)
		self.announceChatCheckBox.SetValue(_getConfig("announceChatMessages"))

		# --- Announce unread and mention badges ---
		self.announceMentionsCheckBox = sHelper.addItem(
			wx.CheckBox(
				self,
				# Translators: label for the announce mention alerts checkbox
				label="Announce unread and &mention alerts",
			)
		)
		self.announceMentionsCheckBox.SetValue(_getConfig("announceMentionAlerts"))

		# --- Verbosity level ---
		verbosityChoices = [
			"Minimal",       # 0
			"Normal",        # 1
			"Verbose",       # 2
			"Extra verbose", # 3
		]
		self.verbosityChoice = sHelper.addLabeledControl(
			# Translators: label for the verbosity selector
			"&Verbosity level:",
			wx.Choice,
			choices=verbosityChoices,
		)
		self.verbosityChoice.SetSelection(_getConfig("verbosityLevel"))

	def isValid(self):
		"""Validate settings before saving."""
		prefix = self.prefixEdit.GetValue().strip()
		if not prefix:
			# Translators: error when prefix key is blank
			gui.messageBox(
				"The command prefix key cannot be empty.",
				"Validation Error",
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return False
		return True

	def onSave(self):
		"""Write settings to config and notify the app module."""
		new_prefix = self.prefixEdit.GetValue().strip()
		old_prefix = _getConfig("commandPrefix")

		# --- Conflict warning ---
		if new_prefix != old_prefix:
			if self._checkGestureConflict(new_prefix):
				result = gui.messageBox(
					'The key "%s" is already assigned to another gesture '
					"or NVDA command.  Using it as the Discord command "
					"prefix may cause conflicts.\n\n"
					"Do you want to use it anyway?" % new_prefix,
					"Key Conflict Warning",
					wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
					self,
				)
				if result != wx.YES:
					# Revert the text field and don't save the prefix
					self.prefixEdit.SetValue(old_prefix)
					return

		_setConfig("commandPrefix", new_prefix)
		_setConfig("announceChatMessages", self.announceChatCheckBox.IsChecked())
		_setConfig("announceMentionAlerts", self.announceMentionsCheckBox.IsChecked())
		_setConfig("verbosityLevel", self.verbosityChoice.GetSelection())

	@staticmethod
	def _checkGestureConflict(key):
		"""Return True if 'kb:<key>' is bound to a script somewhere."""
		gesture_id = "kb:%s" % key
		try:
			normalised = inputCore.normalizeGestureIdentifier(gesture_id)
		except Exception:
			return False

		# Check user gesture map
		try:
			user_map = inputCore.manager.userGestureMap
			for cls_name, module, gesture, script_name in user_map.getAll():
				try:
					if inputCore.normalizeGestureIdentifier(gesture) == normalised:
						return True
				except Exception:
					continue
		except Exception:
			pass

		# Check locale gesture map
		try:
			locale_map = inputCore.manager.localeGestureMap
			for cls_name, module, gesture, script_name in locale_map.getAll():
				try:
					if inputCore.normalizeGestureIdentifier(gesture) == normalised:
						return True
				except Exception:
					continue
		except Exception:
			pass

		return False


# ---------------------------------------------------------------------------
# Global plugin
# ---------------------------------------------------------------------------

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	"""Global plugin that registers the Discord add-on config and settings."""

	def __init__(self):
		super().__init__()
		NVDASettingsDialog.categoryClasses.append(DiscordAddonSettingsPanel)
		log.info("Discord Enhancements global plugin loaded")

	def terminate(self):
		try:
			NVDASettingsDialog.categoryClasses.remove(
				DiscordAddonSettingsPanel,
			)
		except ValueError:
			pass
		log.info("Discord Enhancements global plugin unloaded")
