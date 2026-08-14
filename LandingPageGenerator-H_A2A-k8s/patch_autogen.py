# Patch autogen-core to record tool/agent I/O in OTel spans for Langfuse
# Handles both fresh installs AND images already patched with broken agent_name

# Patch 1: tools/_base.py - add input.value/output.value to tool spans
path = '/usr/local/lib/python3.11/site-packages/autogen_core/tools/_base.py'
with open(path) as f:
    c = f.read()
c = c.replace(
    'with trace_tool_span(\n            tool_name=self._name,\n            tool_description=self._description,\n            tool_call_id=call_id,\n        ):',
    'with trace_tool_span(\n            tool_name=self._name,\n            tool_description=self._description,\n            tool_call_id=call_id,\n        ) as span:'
)
c = c.replace(
    'return_value = await self.run(self._args_type.model_validate(args), cancellation_token)\n\n        # Log the tool call event',
    'return_value = await self.run(self._args_type.model_validate(args), cancellation_token)\n            span.set_attribute("input.value", str(dict(args))[:5000])\n            span.set_attribute("output.value", self.return_value_as_string(return_value)[:5000])\n\n        # Log the tool call event'
)
with open(path, 'w') as f:
    f.write(c)

# Patch 2: _genai.py - add input.value, handling all versions
path2 = '/usr/local/lib/python3.11/site-packages/autogen_core/_telemetry/_genai.py'
with open(path2) as f:
    c2 = f.read()

# Version A: original (no finally block)
old_a = '            yield span\n        except Exception as e:\n            # Set the exception details on the span if an error occurs\n            span.record_exception(e)\n            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))\n            span.set_attribute(ERROR_TYPE, type(e).__name__)\n            raise'
# Version B: already patched with broken agent_name  
old_b = '            yield span\n        except Exception as e:\n            span.record_exception(e)\n            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))\n            span.set_attribute(ERROR_TYPE, type(e).__name__)\n            raise\n        finally:\n            span.set_attribute("input.value", f"Agent: {agent_name}" if agent_name else "unknown")'

new = '            yield span\n        except Exception as e:\n            span.record_exception(e)\n            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))\n            span.set_attribute(ERROR_TYPE, type(e).__name__)\n            raise\n        finally:\n            _n = locals().get("agent_name") or locals().get("tool_name") or "unknown"\n            span.set_attribute("input.value", str(_n))'

c2 = c2.replace(old_a, new)
c2 = c2.replace(old_b, new)
with open(path2, 'w') as f:
    f.write(c2)
print('autogen patches applied')
