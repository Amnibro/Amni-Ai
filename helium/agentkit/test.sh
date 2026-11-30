#!/bin/sh
cd "$(dirname "$0")/.." && AMNI_SKILL_DIRS=/tmp/agentkit-test-skills AMNI_SKILL_AUTO_APPROVE=0 AGENTKIT_FIXTURES="$PWD/agentkit/fixtures" "${HC:-hc}" agentkit_test.amni
