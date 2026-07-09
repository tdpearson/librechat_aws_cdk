import os
from librechat_cdk.config.settings import Settings

def test_settings_override():
    # Test NAT_GATEWAYS override
    os.environ["NAT_GATEWAYS"] = "1"
    # We need to re-import or reload Settings since it's initialized at module level
    import importlib
    import librechat_cdk.config.settings as settings_module
    importlib.reload(settings_module)
    
    print(f"NAT_GATEWAYS: {settings_module.Settings.NAT_GATEWAYS}")
    assert settings_module.Settings.NAT_GATEWAYS == 1

    # Test ECS_MIN_CAPACITY override
    os.environ["ECS_MIN_CAPACITY"] = "1"
    importlib.reload(settings_module)
    
    print(f"ECS_MIN_CAPACITY: {settings_module.Settings.ECS_MIN_CAPACITY}")
    assert settings_module.Settings.ECS_MIN_CAPACITY == 1

    print("All settings overrides verified successfully!")

if __name__ == "__main__":
    test_settings_override()
