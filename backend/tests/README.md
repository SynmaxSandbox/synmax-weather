# Weather Data Project Test Suite

This directory contains all tests for the weather data project, organized into different categories for better maintainability and clarity.

## Directory Structure

```
tests/
├── __init__.py                 # Test package initialization
├── conftest.py                 # Pytest configuration and shared fixtures
├── README.md                   # This file
├── unit/                       # Unit tests for individual components
│   ├── __init__.py
│   ├── test_gcp_authentication.py  # GCP authentication tests
│   └── test_region_utilities.py    # Region utilities tests
├── integration/                # Integration tests for component interactions
│   ├── __init__.py
│   └── test_gcs_region_integration.py  # GCS + Region integration tests
└── fixtures/                   # Test data and fixtures
    └── __init__.py
```

## Running Tests

### Using the Test Runner Script

The easiest way to run tests is using the provided `run_tests.py` script:

```bash
# Run all tests
python run_tests.py

# Run only unit tests
python run_tests.py --type unit

# Run only integration tests
python run_tests.py --type integration

# Run tests with specific markers
python run_tests.py --markers gcp

# Run with coverage reporting
python run_tests.py --coverage

# Verbose output
python run_tests.py --verbose
```

### Using Pytest Directly

You can also run tests directly with pytest:

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/unit/test_gcp_authentication.py

# Run tests with specific markers
pytest -m gcp

# Run with coverage
pytest --cov=app --cov-report=html
```

## Test Categories

### Unit Tests (`tests/unit/`)

Unit tests focus on testing individual components in isolation:

- **`test_gcp_authentication.py`**: Tests for GCP authentication and basic GCS operations
- **`test_region_utilities.py`**: Tests for region management and download utilities

### Integration Tests (`tests/integration/`)

Integration tests verify that different components work together correctly:

- **`test_gcs_region_integration.py`**: Tests the integration between GCS utilities and region utilities

### Fixtures (`tests/fixtures/`)

This directory contains test data and fixtures that can be shared across tests.

## Test Markers

Tests can be marked with specific labels for selective running:

- `@pytest.mark.unit`: Unit tests
- `@pytest.mark.integration`: Integration tests
- `@pytest.mark.slow`: Slow running tests
- `@pytest.mark.gcp`: Tests requiring GCP authentication
- `@pytest.mark.gcs`: Tests requiring GCS access

## Writing New Tests

When adding new tests:

1. **Unit tests** go in `tests/unit/` and test individual functions/classes
2. **Integration tests** go in `tests/integration/` and test component interactions
3. **Test files** should be named `test_*.py`
4. **Test functions** should be named `test_*`
5. **Test classes** should be named `Test*`

### Example Test Structure

```python
import pytest
from unittest.mock import Mock, patch
from app.utils.your_module import YourClass

class TestYourClass:
    """Test YourClass functionality."""
    
    def test_your_method_success(self):
        """Test successful execution of your_method."""
        # Arrange
        instance = YourClass()
        
        # Act
        result = instance.your_method()
        
        # Assert
        assert result is not None
    
    def test_your_method_with_mock(self):
        """Test your_method with mocked dependencies."""
        with patch('app.utils.your_module.some_dependency') as mock_dep:
            mock_dep.return_value = "mocked_value"
            
            instance = YourClass()
            result = instance.your_method()
            
            assert result == "expected_result"
            mock_dep.assert_called_once()
```

## Fixtures

Common fixtures are defined in `conftest.py`:

- `gcs_utils`: GCS utilities instance
- `region_manager`: Region manager instance
- `region_downloader`: Region downloader instance
- `test_bucket_name`: Test bucket name
- `test_gcs_path`: Test GCS path

## Continuous Integration

These tests are designed to work in CI/CD environments:

- Tests that require GCP authentication are marked with `@pytest.mark.gcp`
- Tests that require GCS access are marked with `@pytest.mark.gcs`
- Mock-based tests can run without external dependencies
- Integration tests verify real functionality when possible

## Coverage

To generate coverage reports:

```bash
# HTML coverage report
pytest --cov=app --cov-report=html

# Terminal coverage report
pytest --cov=app --cov-report=term

# Both
pytest --cov=app --cov-report=html --cov-report=term
```

Coverage reports will be generated in the `htmlcov/` directory.
