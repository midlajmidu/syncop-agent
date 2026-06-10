import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from dependencies.rate_limit import check_auth_rate_limit, limiter, get_client_ip
from config import settings

def test_sliding_window_limiter():
    # Clear limiter state
    limiter._history.clear()
    
    # Test allowed requests
    for _ in range(5):
        assert limiter.is_allowed("test_limiter", "user1", 5, 60) is True
        
    # 6th request within the window should be blocked
    assert limiter.is_allowed("test_limiter", "user1", 5, 60) is False

@patch("dependencies.rate_limit.get_client_ip")
def test_check_auth_rate_limit(mock_ip):
    limiter._history.clear()
    mock_ip.return_value = "1.2.3.4"
    mock_request = MagicMock()
    
    # Perform allowed requests
    for _ in range(settings.AUTH_REQUESTS_PER_MINUTE):
        check_auth_rate_limit(mock_request)
        
    # Exceeding the limit should raise 429
    with pytest.raises(HTTPException) as exc_info:
        check_auth_rate_limit(mock_request)
        
    assert exc_info.value.status_code == 429
