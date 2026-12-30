# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
"""
Tests for the dogshell configuration.
"""

import os
import shutil
import stat
import tempfile
import unittest

import mock

from datadog.dogshell.common import DogshellConfig


class TestDogshellConfig(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.directory)
        self.config_file = os.path.join(self.directory, ".dogrc")

    def create_config_file(self):
        answers = ["y", "apikey123", "app_key456"]
        with mock.patch("datadog.dogshell.common.get_input", side_effect=answers):
            config = DogshellConfig()
            config.load(self.config_file, None, None, None)
        return config

    def test_created_config_file_can_be_loaded(self):
        for config in (self.create_config_file(), DogshellConfig()):
            config.load(self.config_file, None, None, None)
            self.assertEqual(config["api_key"], "apikey123")
            self.assertEqual(config["app_key"], "app_key456")

    @unittest.skipIf(os.name == "nt", "Windows has no permission bits for group and others")
    def test_created_config_file_is_private(self):
        self.addCleanup(os.umask, os.umask(0o022))
        self.create_config_file()
        self.assertEqual(stat.S_IMODE(os.stat(self.config_file).st_mode), 0o600)
