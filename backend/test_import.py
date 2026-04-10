import sys
try:
    import ai.gemini_analyzer as ga
    print(f"Module loaded: {ga}")
    print(f"Has run_analysis: {hasattr(ga, 'run_analysis')}")
    print(f"run_analysis is: {getattr(ga, 'run_analysis', 'NOT FOUND')}")
except Exception as e:
    import traceback
    traceback.print_exc()
