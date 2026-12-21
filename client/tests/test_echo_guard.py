"""Regression tests for the echo guard between two mutually-controlling
machines (LocalMachine.isReplayingRemoteOutput + NVDASlavePatcher).

The first version of the guard only checked the replay mark inside
SlaveSession.speak - but NVDASlavePatcher dispatches its callbacks via
wx.CallAfter (callback_manager.py), so SlaveSession.speak ran after the mark
was already cleared and replayed remote speech was forwarded anyway
(measured live 2026-12-21: ~550 speak messages/s). These tests run the real
LocalMachine and NVDASlavePatcher against stub NVDA modules, with a
wx.CallAfter that queues instead of calling immediately - the property the
first version silently relied on not holding.

Run with the system python3:
    python3 -m unittest discover -s tests -v
"""
import sys
import types
import unittest
from unittest import mock

from test_menu_and_dialogs import _install_stub_modules, PKG_DIR


class _Registrar:
	def register(self, *a, **kw): pass
	def unregister(self, *a, **kw): pass


def _install_nvda_stubs():
	_install_stub_modules()
	for name in ("api", "nvwave", "tones", "inputCore", "scriptHandler", "brailleInput", "ui"):
		sys.modules.setdefault(name, types.ModuleType(name))
	braille = sys.modules.setdefault("braille", types.ModuleType("braille"))
	for ep in ("decide_enabled", "displayChanged", "displaySizeChanged", "pre_writeCells", "filter_displaySize"):
		if not hasattr(braille, ep):
			setattr(braille, ep, _Registrar())
	if not hasattr(braille, "handler"):
		braille.handler = types.SimpleNamespace(displaySize=0, _writeCells=lambda cells: None)
	if not hasattr(braille, "BrailleDisplayGesture"):
		braille.BrailleDisplayGesture = type("BrailleDisplayGesture", (), {})
	brailleInput = sys.modules["brailleInput"]
	if not hasattr(brailleInput, "BrailleInputGesture"):
		brailleInput.BrailleInputGesture = type("BrailleInputGesture", (), {})
	speech = sys.modules.get("speech")
	if speech is None or not hasattr(speech, "_manager"):
		speech = types.ModuleType("speech")
		speech.__path__ = []
		speech._manager = types.SimpleNamespace(speak=None, cancel=lambda: None)
		speech.pauseSpeech = None
		speech.speech = types.SimpleNamespace(_speechState=types.SimpleNamespace(beenCanceled=False))
		sys.modules["speech"] = speech
		priorities = types.ModuleType("speech.priorities")
		priorities.Spri = types.SimpleNamespace(NORMAL="normal")
		sys.modules["speech.priorities"] = priorities
		stypes = types.ModuleType("speech.types")
		stypes.SpeechSequence = list
		sys.modules["speech.types"] = stypes
	systemUtils = sys.modules.setdefault("systemUtils", types.ModuleType("systemUtils"))
	if not hasattr(systemUtils, "hasUiAccess"):
		systemUtils.hasUiAccess = lambda: True
	if "remoteClient" not in sys.modules:
		pkg = types.ModuleType("remoteClient")
		pkg.__path__ = [PKG_DIR]
		pkg.__package__ = "remoteClient"
		sys.modules["remoteClient"] = pkg
	# localMachine imports these siblings; their real versions need Win32/NVDA.
	sys.modules.setdefault("remoteClient.cues", types.ModuleType("remoteClient.cues"))
	sys.modules.setdefault("remoteClient.input", types.ModuleType("remoteClient.input"))
	import remoteClient.localMachine as localMachine
	import remoteClient.nvda_patcher as nvda_patcher
	return localMachine, nvda_patcher, speech


class EchoGuardTests(unittest.TestCase):
	def setUp(self):
		self.localMachine_mod, self.nvda_patcher, self.speech = _install_nvda_stubs()
		self.queue = []
		wx = sys.modules["wx"]
		self._patch = mock.patch.object(
			wx, "CallAfter", lambda f, *a, **kw: self.queue.append((f, a, kw)), create=True
		)
		self._patch.start()
		self.addCleanup(self._patch.stop)
		self.spoken = []
		self.speech._manager.speak = lambda seq, prio: self.spoken.append(seq)
		self.speech.pauseSpeech = lambda switch: None
		self.local = self.localMachine_mod.LocalMachine()
		self.patcher = self.nvda_patcher.NVDASlavePatcher()
		self.patcher.isReplayingRemote = self.local.isReplayingRemoteOutput
		self.forwarded = []
		self.patcher.registerCallback("speak", lambda **kw: self.forwarded.append(("speak", kw)))
		self.patcher.registerCallback("pause_speech", lambda **kw: self.forwarded.append(("pause", kw)))
		self.patcher.patchSpeech()
		self.addCleanup(self.patcher.unpatchSpeech)

	def drain(self):
		while self.queue:
			f, a, kw = self.queue.pop(0)
			f(*a, **kw)

	def test_replayed_remote_speech_is_spoken_but_not_forwarded(self):
		self.local.speak(["from the other machine"], priority="normal")
		self.drain()
		self.assertEqual(self.spoken, [["from the other machine"]])
		self.assertEqual(self.forwarded, [])

	def test_local_speech_is_still_forwarded(self):
		self.speech._manager.speak(["local"], "normal")
		self.drain()
		self.assertEqual([k for k, _ in self.forwarded], ["speak"])

	def test_replayed_pause_is_not_forwarded(self):
		self.local.pauseSpeech(True)
		self.drain()
		self.assertEqual(self.forwarded, [])

	def test_replay_mark_is_cleared_after_replay(self):
		self.local.speak(["remote"], priority="normal")
		self.drain()
		self.assertFalse(self.local.isReplayingRemoteOutput())
		self.speech._manager.speak(["local afterwards"], "normal")
		self.drain()
		self.assertEqual(len(self.forwarded), 1)

	def test_replay_mark_cleared_even_if_playback_raises(self):
		def boom(seq, prio):
			raise RuntimeError("synth died")
		self.patcher.unpatchSpeech()
		self.speech._manager.speak = boom
		self.patcher.patchSpeech()
		self.local.speak(["remote"], priority="normal")
		with self.assertRaises(RuntimeError):
			self.drain()
		self.assertFalse(self.local.isReplayingRemoteOutput())


if __name__ == "__main__":
	unittest.main()
