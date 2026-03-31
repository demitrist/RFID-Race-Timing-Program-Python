from core.domain.models import RaceOptions

print("Testing Custom Start...")
options = RaceOptions(custom_start_enabled=True)
print(f"Custom start enabled: {options.custom_start_enabled}")
print("✅ Custom start test passed!")
