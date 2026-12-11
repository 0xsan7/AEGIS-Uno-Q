"""Synthetic response-contract checks, not hardware transport verification."""

import unittest
import sys
import types
from unittest.mock import patch
from apps.step3.python.rpc_client import call, decode_ack


class Step3Protocol(unittest.TestCase):
    def test_safe_status(self):
        self.assertEqual(decode_ack([1,0,0,0,0,0,0,0,-1,10,0],0,0,0)["state"], 0)

    def test_successful_mutations(self):
        cases = [(1,0,[1,1,0,0,0,0,1,1,0,10,1]),
                 (2,0,[1,2,0,1,0,0,2,2,20,30,1]),
                 (3,10,[1,3,0,1,10,0,3,3,40,50,1]),
                 (4,0,[1,4,0,0,0,0,4,4,-1,51,0])]
        for op, value, ack in cases:
            self.assertEqual(decode_ack(ack,op,op,value)["status"],0)

    def test_rejected_and_latched_snapshots(self):
        self.assertEqual(decode_ack([1,3,7,1,10,0,3,2,50,60,1],3,3,61)["status"],7)
        self.assertEqual(decode_ack([1,4,9,2,0,1,3,2,-1,2000,0],4,1,0)["fault"],1)
        self.assertEqual(decode_ack([1,0,0,2,0,1,3,2,-1,2000,0],0,0,0)["state"],2)

    def test_wrong_shape_and_field_types(self):
        for reply in (None, {}, [], [1]*10, [1]*12):
            with self.assertRaises(ValueError): decode_ack(reply,0,0,0)
        for index in range(11):
            for bad in (True, "1", 1.0, None, -2**31-1, 2**31):
                ack = [1,0,0,0,0,0,0,0,-1,10,0]; ack[index] = bad
                with self.assertRaises(ValueError): decode_ack(ack,0,0,0)

    def test_state_output_fault_lease_invariants(self):
        bad = [[1,0,0,0,1,0,0,0,-1,10,0], [1,0,0,2,10,1,3,2,-1,10,0],
               [1,0,0,2,0,0,3,2,-1,10,0], [1,0,0,1,61,0,3,2,10,10,1],
               [1,0,0,1,10,0,3,2,-1,10,0], [1,0,0,1,10,0,3,2,1500,10,1],
               [1,0,0,0,0,0,0,1,-1,10,0], [1,0,9,0,0,0,0,0,-1,10,0]]
        for ack in bad:
            with self.assertRaises(ValueError): decode_ack(ack,0,0,0)

    def test_wrong_correlation_and_version(self):
        for ack in ([2,0,0,0,0,0,0,0,-1,10,0], [1,1,0,0,0,0,0,0,-1,10,0]):
            with self.assertRaises(ValueError): decode_ack(ack,0,0,0)

    def test_false_success_is_not_accepted(self):
        for op, value in ((3,20), (4,0), (2,0), (99,0), (1,0)):
            with self.assertRaises(ValueError):
                decode_ack([1,3,0,1,10,0,3,3,40,50,1],3,op,value)

    def test_local_invalid_inputs_do_not_need_runtime(self):
        for kwargs in ({"request_id":True}, {"operation":2**31}, {"value":-2**31-1},
                       {"version":False}, {"observed_tick":"10"}, {"timeout":0},
                       {"timeout":float("nan")}, {"timeout":True}, {"timeout":1.1}):
            self.assertEqual(call(**kwargs)["result"],"client_error")

    def test_bridge_argument_order_and_single_call(self):
        calls = []
        def bridge_call(method, *params, timeout):
            calls.append((method, params, timeout))
            return [1,1,0,0,0,0,1,1,0,10,1]
        modules = {"arduino": types.ModuleType("arduino"),
                   "arduino.app_utils": types.SimpleNamespace(Bridge=types.SimpleNamespace(call=bridge_call))}
        with patch.dict(sys.modules, modules):
            result = call(1,1,0,10)
        self.assertEqual(result["result"],"success")
        self.assertEqual(calls,[("aegis.safety",(1,1,1,0,10),0.5)])

    def test_transport_timeout_unknown_delivery_no_retry_or_ack(self):
        calls = []
        def bridge_call(method, *params, timeout):
            calls.append(params)
            raise TimeoutError("offline injected timeout")
        modules = {"arduino": types.ModuleType("arduino"),
                   "arduino.app_utils": types.SimpleNamespace(Bridge=types.SimpleNamespace(call=bridge_call))}
        with patch.dict(sys.modules, modules):
            result = call(1,1,0,10)
        self.assertEqual(len(calls),1)
        self.assertEqual(result["delivery"],"unknown")
        self.assertNotIn("ack",result)
        self.assertEqual(result["result"],"communication_error")

    def test_unsupported_runtime_is_not_sent(self):
        def bridge_call(method, *params):
            self.fail("incompatible API must not be invoked")
        modules = {"arduino": types.ModuleType("arduino"),
                   "arduino.app_utils": types.SimpleNamespace(Bridge=types.SimpleNamespace(call=bridge_call))}
        with patch.dict(sys.modules, modules):
            result = call()
        self.assertEqual(result["delivery"],"not_sent")
        self.assertNotIn("ack",result)


if __name__ == "__main__":
    unittest.main()
