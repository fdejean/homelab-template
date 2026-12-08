"""Exercise power transitions with a simulated Kubernetes API and no hardware."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import wake_controller as controller


class PowerTests(unittest.TestCase):
    def setUp(self):
        spec = {
            "mechanism": "wol", "mac": "02:00:00:00:00:02",
            "pve_node": "compute", "pve_endpoint": "https://compute.example.invalid",
        }
        self.node = SimpleNamespace(
            metadata=SimpleNamespace(name="worker", labels={}, annotations={}),
            spec=SimpleNamespace(unschedulable=False),
            status=SimpleNamespace(conditions=[SimpleNamespace(type="Ready", status="True")], addresses=[]),
        )
        self.core = Mock()
        self.core.list_node.return_value.items = [self.node]
        self.core.list_pod_for_all_namespaces.return_value.items = []
        config = patch.multiple(
            controller, DRY_RUN=False, PVE_TOKEN="synthetic", AM_URL="",
            POWER_MAP={"worker": spec}, last_busy={"worker": 0}, last_wake={},
            slept=set(), confirmed_down=set(), wake_since={}, unresponsive=set(),
        )
        config.start()
        self.addCleanup(config.stop)

    def test_dry_run_writes_nothing(self):
        with patch.object(controller, "DRY_RUN", True), patch.object(controller, "proxmox_node_shutdown") as power:
            controller.reconcile(self.core)
        self.core.patch_node.assert_not_called()
        self.core.create_namespaced_pod_eviction.assert_not_called()
        power.assert_not_called()

    def test_manually_cordoned_and_always_on_nodes_are_ignored(self):
        for labels, cordoned in [({}, True), ({"homelab.io/power": "always_on"}, False),
                                 ({"node-role.kubernetes.io/control-plane": ""}, False)]:
            with self.subTest(labels=labels, cordoned=cordoned), patch.object(controller, "power_off") as power:
                self.node.metadata.labels = labels
                self.node.spec.unschedulable = cordoned
                controller.reconcile(self.core)
                power.assert_not_called()
                self.core.patch_node.assert_not_called()

    def test_scheduling_race_defers_shutdown(self):
        with patch.object(controller, "workload_count", side_effect=[0, 1]), patch.object(controller, "power_off") as power:
            controller.reconcile(self.core)
            power.assert_not_called()
        transitions = [call.args[1]["spec"]["unschedulable"] for call in self.core.patch_node.call_args_list]
        self.assertEqual(transitions, [True, False])

    def test_idle_worker_returns_to_schedule_after_power_cycle(self):
        with patch.object(controller, "power_off") as power:
            controller.reconcile(self.core)
            power.assert_called_once_with("worker")
        self.node.metadata.annotations[controller.SLEEP_ANNOTATION] = "true"
        self.node.spec.unschedulable = True
        self.node.status.conditions[0].status = "False"
        controller.reconcile(self.core)
        self.node.status.conditions[0].status = "True"
        controller.reconcile(self.core)
        self.assertFalse(self.core.patch_node.call_args.args[1]["spec"]["unschedulable"])
        self.assertNotIn("worker", controller.slept)


if __name__ == "__main__":
    unittest.main()
