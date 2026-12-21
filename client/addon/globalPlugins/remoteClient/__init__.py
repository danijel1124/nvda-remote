import addonHandler
import ui
from globalPluginHandler import GlobalPlugin as _GlobalPlugin
from logHandler import log
from scriptHandler import script

from .client import RemoteClient

try:
	addonHandler.initTranslation()
except addonHandler.AddonError:
	log.warning(
		"Unable to initialise translations. This may be because the addon is running from NVDA scratchpad."
	)


class GlobalPlugin(_GlobalPlugin):
	scriptCategory: str = _("NVDA Remote")
	client: RemoteClient

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.client = RemoteClient()
		self.client.registerLocalScript(self.script_sendKeys)
		from . import configuration
		import gui
		configuration.migrate_config(gui.mainFrame)
		configuration.minify_config(gui.mainFrame)
		configuration.migrate_legacy_token(gui.mainFrame, self.client)

	def terminate(self):
		self.client.terminate()

	@script(
		description=_("""Mute or unmute the speech coming from the remote computer""")
	)
	def script_toggle_remote_mute(self, gesture):
		self.client.toggleMute()

	@script(
		gesture="kb:control+shift+NVDA+c",
		description=_("Sends the contents of the clipboard to the remote machine"),
	)
	def script_push_clipboard(self, gesture):
		self.client.pushClipboard()

	@script(description=_("""Copies a link to the remote session to the clipboard"""))
	def script_copy_link(self, gesture):
		self.client.copyLink()
		ui.message(_("Copied link"))

	@script(
		gesture="kb:alt+NVDA+pageDown", description=_("""Disconnect a remote session""")
	)
	def script_disconnect(self, gesture):
		if not self.client.isConnected:
			ui.message(_("Not connected."))
			return
		self.client.disconnect()

	@script(
		# No default gesture - can be assigned under NVDA's Input Gestures.
		# Translators: Documentation string for the script that disconnects the computers controlling this one.
		description=_("Disconnects the computers that are currently controlling this computer")
	)
	def script_revoke_control(self, gesture):
		self.client.revokeControl()

	@script(
		gesture="kb:alt+NVDA+pageUp", description=_("""Connect to a remote computer""")
	)
	def script_connect(self, gesture):
		# Connecting always means "to the control server" (slave) - a master
		# connection to control another machine is independent and doesn't
		# block this.
		if self.client.isConnectedAsSlave() or self.client.connecting:
			return
		self.client.doConnect()

	@script(
		# Translators: Documentation string for the script that toggles the control between guest and host machine.
		description=_("Toggles the control between guest and host machine"),
		gesture="kb:f11",
	)
	def script_sendKeys(self, gesture):
		self.client.toggleRemoteKeyControl(gesture)
