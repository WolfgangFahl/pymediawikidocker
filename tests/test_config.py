"""
Created on 2023-04-06

@author: wf
"""

import json
import tempfile
from unittest.mock import patch

from basemkit.basetest import Basetest

from mwdocker.config import Host, MwClusterConfig, MwConfig
from mwdocker.docker import DBStatus, DockerApplication
from mwdocker.mwcluster import MediaWikiCluster
from mwdocker.mwdocker_cmd import MediaWikiDockerCmd
from mwdocker.version import Version


class TestConfig(Basetest):
    """
    test the Mediawiki Cluster configuration
    """

    def setUp(self, debug=False, profile=True):
        Basetest.setUp(self, debug=debug, profile=profile)

    def testDefaults(self):
        """
        test the defaults
        """
        mwClusterConfig = MwClusterConfig()
        expected = {
            "version": "1.43.15",
            "smw_version": None,
            "extensionNameList": [
                "Admin Links",
                "Header Tabs",
                "ParserFunctions",
                "SyntaxHighlight",
                "Variables",
            ],
            "extensionJsonFile": None,
            "user": "Sysop",
            "prefix": "mw",
            "password_length": 15,
            "password": "sysop-1234!",
            "random_password": False,
            "force_user": False,
            "mySQLRootPassword": None,
            "mySQLPassword": None,
            "logo": "$wgResourceBasePath/resources/assets/wiki.png",
            "port": 9080,
            "sql_port": 9306,
            "sql_host": "127.0.0.1",
            "prot": "http",
            "host": Host.get_default_host(),
            "lenient": True,
            "article_path": "",
            "script_path": "",
            "container_base_name": "mw-143",
            "db_container_name": "mw-143-db",
            "networkName": "mwNetwork",
            "mariaDBVersion": "11.8",
            "forceRebuild": False,
            "debug": False,
            "verbose": True,
            "wikiId": None,
            "versions": ["1.39.17", "1.43.15", "1.44.6", "1.45.10", "1.46.6", "1.47.2"],
            "base_port": 9080,
            "gid": 33,
            "uid": 33,
            "bind_mount": False,
            "docker_path": mwClusterConfig.docker_path,
        }

        mwd = mwClusterConfig.as_dict()
        debug = self.debug
        # debug=True
        if debug:
            print(mwd)
            print(json.dumps(mwd, indent=2))
        self.maxDiff = None
        self.assertEqual(expected, mwd)

    def testSaveAndLoad(self):
        """
        test saving a reloading configuration
        """
        config = MwConfig()
        config_dict = config.as_dict()
        debug = self.debug
        if debug:
            print(config.as_json())
        config.docker_path = "/tmp"
        path = config.save()
        if debug:
            print(path)
        config2 = config.load(path)
        if debug:
            print(config2.as_json())
        config2_dict = config.as_dict()
        for key, value in config_dict.items():
            if key != "docker_path":
                self.assertEqual(value, config2_dict[key], key)

    def testArgs(self):
        """
        test command line argument handling
        """
        mwdocker_cmd = MediaWikiDockerCmd(version=Version)
        argv_examples = [
            (
                ["--prot", "https"],
                {"prot": "https"},
            ),
            (
                ["--url", "http://profiwiki.bitplan.com"],
                {"prot": "http", "host": "profiwiki.bitplan.com", "script_path": ""},
            ),
        ]
        for argv, expected in argv_examples:
            mwClusterConfig = mwdocker_cmd.getMwConfig(argv)
            json_str = mwClusterConfig.as_json()
            debug = self.debug
            # debug = True
            if debug:
                print(json_str)
                for key, value in expected.items():
                    self.assertEqual(value, getattr(mwClusterConfig, key))

    def test_random_password(self):
        """
        test the random password generation
        """
        config = MwClusterConfig()
        for length, chars in [(11, 15), (13, 18), (15, 20)]:
            rp = config.create_random_password(length)
            debug = self.debug
            if debug:
                print(f"{length} bytes:{len(rp)} chars:{rp}")
            self.assertEqual(chars, len(rp))

    def test_single_version_container_name(self):
        """
        test that a single version cluster derives the container names
        from the application version and keeps an explicit name - see #127
        """
        with tempfile.TemporaryDirectory() as docker_path:
            for argv, expected_name, expected_db in [
                (["-vl", "1.47.2"], "mw-147", "mw-147-db"),
                (["-vl", "1.47.2", "-cn", "mywiki"], "mywiki", "mywiki-db"),
                (["-vl", "1.39.17", "1.47.2"], None, None),
            ]:
                cmd = MediaWikiDockerCmd(version=Version)
                config = cmd.getMwConfig(argv + ["-dp", docker_path])
                cluster = MediaWikiCluster(config)
                count = len(config.versions)
                for i, version in enumerate(config.versions):
                    app = cluster.getDockerApplication(i, count, version)
                    name = expected_name or f"mw-{app.config.shortVersion}"
                    db = expected_db or f"{name}-db"
                    if self.debug:
                        print(f"{argv}: {app.config.container_base_name}")
                    self.assertEqual(name, app.config.container_base_name)
                    self.assertEqual(db, app.config.db_container_name)

    def test_start_exit_code(self):
        """
        test that a failed database connection gives exit code 1
        and skips the MediaWiki setup - see #128
        """
        with tempfile.TemporaryDirectory() as docker_path:
            for db_ok, expected_exit_code, expected_setups in [
                (False, 1, 0),
                (True, 0, 1),
            ]:
                cmd = MediaWikiDockerCmd(version=Version)
                config = cmd.getMwConfig(["-vl", "1.47.2", "-dp", docker_path, "-q"])
                cluster = MediaWikiCluster(config)
                cluster.apps["1.47.2"] = cluster.getDockerApplication(0, 1, "1.47.2")
                db_status = DBStatus(
                    attempts=1,
                    max_tries=9,
                    ok=db_ok,
                    msg="SQL-Connection test",
                    ex=None if db_ok else Exception("1045 Access denied"),
                )
                with (
                    patch.object(MediaWikiCluster, "checkDocker", return_value=0),
                    patch.object(DockerApplication, "up"),
                    patch.object(
                        DockerApplication, "checkDBConnection", return_value=db_status
                    ),
                    patch.object(DockerApplication, "setupMediaWiki") as setup,
                ):
                    exit_code = cluster.start()
                self.assertEqual(expected_exit_code, exit_code)
                self.assertEqual(expected_setups, setup.call_count)
