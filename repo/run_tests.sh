#!/bin/bash
set -e

SERVICE_NAME="dormsafe"

echo "============================================="
echo " DormSafe Compliance Suite — Docker Compose Runner"
echo "============================================="

# Optional: Ensure the test containers are built and ready
echo "Preparing containers..."
docker-compose build "$SERVICE_NAME"

TOTAL=0
PASSED=0
FAILED=0
ERRORS=""

run_test_suite() {
    local name="$1"
    local path="$2"
    local report_file="/tmp/dormsafe_${name// /_}.txt"

    echo "--- $name (via Docker Compose) ---"

    # --rm: Removes the container after the test finishes
    # -T:  Disables pseudo-TTY (better for CI/CD logs)
    if docker-compose run --rm -T "$SERVICE_NAME" python -m pytest "$path" -v --tb=short --no-header 2>&1 | tee "$report_file"; then
        true
    fi

    local suite_passed=$(grep -c "PASSED" "$report_file" 2>/dev/null || echo "0")
    local suite_failed=$(grep -c "FAILED" "$report_file" 2>/dev/null || echo "0")
    
    PASSED=$((PASSED + suite_passed))
    FAILED=$((FAILED + suite_failed))
    TOTAL=$((TOTAL + suite_passed + suite_failed))

    if [ "$suite_failed" -gt 0 ]; then
        ERRORS="${ERRORS}\n - ${name}: Some tests failed"
    fi
    echo ""
}

# Backend API Tests
run_test_suite "Backend API Tests" "backend/tests/api/"

# Backend Unit Tests
run_test_suite "Backend Unit Tests" "backend/tests/unit/"

run_test_suite "Backend Unit Tests" "backend/tests/e2e/"

echo "============================================="
echo " TEST SUMMARY"
echo "============================================="
echo " Total:  $TOTAL"
echo " Passed: $PASSED"
echo " Failed: $FAILED"

if [ -n "$ERRORS" ]; then
    echo -e "\n Errors:$ERRORS"
fi
echo "============================================="

if [ "$FAILED" -gt 0 ]; then
    exit 1
fi

echo "All tests passed in Docker!"
exit 0
