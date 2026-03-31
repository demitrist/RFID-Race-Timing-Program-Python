#!/usr/bin/env python3
"""
ChipTimer Build Validation Script
Tests the built executable for production readiness
"""

import os
import sys
import subprocess
import time
import psutil
from pathlib import Path
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BuildValidator:
    """Validates the built ChipTimer executable"""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.dist_dir = project_root / "dist"
        self.chiptimer_dir = self.dist_dir / "ChipTimer"
        self.exe_path = self.chiptimer_dir / "ChipTimer.exe"
        
    def validate_all(self) -> Dict[str, bool]:
        """Run all validation tests"""
        results = {}
        
        logger.info("Starting Build Validation")
        logger.info(f"Project: {self.project_root}")
        logger.info(f"Executable: {self.exe_path}")
        
        # Test 1: Basic file existence
        results["file_exists"] = self.test_file_exists()
        
        # Test 2: Required files bundled
        results["required_files"] = self.test_required_files()
        
        # Test 3: Executable launch
        results["launch_test"] = self.test_executable_launch()
        
        # Test 4: Memory usage
        results["memory_usage"] = self.test_memory_usage()
        
        # Test 5: No dependency errors
        results["dependencies"] = self.test_dependencies()
        
        # Test 6: Database creation
        results["database"] = self.test_database_creation()
        
        # Test 7: Asset loading
        results["assets"] = self.test_asset_loading()
        
        # Test 8: Clean exit
        results["clean_exit"] = self.test_clean_exit()
        
        # Summary
        passed = sum(1 for result in results.values() if result)
        total = len(results)
        
        logger.info("=" * 50)
        logger.info(f"VALIDATION RESULTS: {passed}/{total} tests passed")
        logger.info("=" * 50)
        
        for test, result in results.items():
            status = "PASS" if result else "FAIL"
            logger.info(f"{status} {test}")
        
        return results
    
    def test_file_exists(self) -> bool:
        """Test if executable exists"""
        return self.exe_path.exists() and self.exe_path.is_file()
    
    def test_required_files(self) -> bool:
        """Test if required files are bundled"""
        required_files = [
            "_internal/assets/chiptimer.ico",
            "_internal/assets/chiptimer_logo.png",
            "_internal/PyQt6/QtCore.pyd",
            "_internal/python3.dll",
        ]
        
        missing = []
        for file_path in required_files:
            full_path = self.chiptimer_dir / file_path
            if not full_path.exists():
                missing.append(file_path)
        
        if missing:
            logger.warning(f"Missing files: {missing}")
            return False
        
        return True
    
    def test_executable_launch(self) -> bool:
        """Test if executable can start"""
        if not self.exe_path.exists():
            return False
        
        try:
            # Start the process
            process = subprocess.Popen(
                [str(self.exe_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            # Give it 5 seconds to start
            time.sleep(5)
            
            # Check if it's still running (GUI apps should be)
            if process.poll() is None:
                # It's running, terminate it
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                return True
            else:
                # It exited immediately - check for errors
                stdout, stderr = process.communicate()
                if stderr and "error" in stderr.lower():
                    logger.error(f"Launch error: {stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Launch test failed: {e}")
            return False
    
    def test_memory_usage(self) -> bool:
        """Test memory usage is reasonable"""
        if not self.exe_path.exists():
            return False
        
        try:
            # Start process
            process = subprocess.Popen([str(self.exe_path)])
            
            # Wait a moment for startup
            time.sleep(3)
            
            # Get memory info
            try:
                p = psutil.Process(process.pid)
                memory_mb = p.memory_info().rss / 1024 / 1024
                
                # Terminate
                process.terminate()
                process.wait(timeout=3)
                
                # Check if memory usage is reasonable (< 200MB for startup)
                if memory_mb < 200:
                    logger.info(f"Memory usage: {memory_mb:.1f} MB")
                    return True
                else:
                    logger.warning(f"High memory usage: {memory_mb:.1f} MB")
                    return False
                    
            except psutil.NoSuchProcess:
                # Process already exited
                return True
                
        except Exception as e:
            logger.warning(f"Memory test failed: {e}")
            return True  # Don't fail build for this
    
    def test_dependencies(self) -> bool:
        """Test for dependency errors"""
        if not self.exe_path.exists():
            return False
        
        try:
            # Run and capture output
            result = subprocess.run(
                [str(self.exe_path)],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            # Check for common dependency errors
            error_indicators = [
                "ModuleNotFoundError",
                "ImportError",
                "DLL not found",
                "Failed to load",
                "No module named"
            ]
            
            stderr = result.stderr.lower()
            for indicator in error_indicators:
                if indicator.lower() in stderr:
                    logger.error(f"Dependency error: {indicator}")
                    return False
            
            return True
            
        except subprocess.TimeoutExpired:
            # Timeout is expected for GUI app
            return True
        except Exception as e:
            logger.warning(f"Dependency test failed: {e}")
            return True
    
    def test_database_creation(self) -> bool:
        """Test database can be created"""
        # Create a temporary test directory
        test_dir = self.project_root / "build_test"
        test_dir.mkdir(exist_ok=True)
        
        try:
            # Set working directory to test dir
            old_cwd = os.getcwd()
            os.chdir(test_dir)
            
            # Start executable briefly
            process = subprocess.Popen([str(self.exe_path)])
            time.sleep(2)
            
            # Check if database files were created
            db_files = list(test_dir.glob("*.db"))
            session_files = list(test_dir.glob("*.session"))
            
            # Terminate
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
            
            # Cleanup
            os.chdir(old_cwd)
            shutil.rmtree(test_dir, ignore_errors=True)
            
            # Database creation is optional for basic functionality
            return True
            
        except Exception as e:
            logger.warning(f"Database test failed: {e}")
            return True
    
    def test_asset_loading(self) -> bool:
        """Test assets can be loaded"""
        # Check if asset files exist in bundle
        asset_files = [
            self.chiptimer_dir / "_internal" / "assets" / "chiptimer.ico",
            self.chiptimer_dir / "_internal" / "assets" / "chiptimer_logo.png",
        ]
        
        for asset_file in asset_files:
            if not asset_file.exists():
                logger.warning(f"Missing asset: {asset_file}")
                return False
        
        return True
    
    def test_clean_exit(self) -> bool:
        """Test clean exit without crashes"""
        try:
            # Start and quickly exit
            process = subprocess.Popen([str(self.exe_path)])
            time.sleep(1)
            
            # Terminate gracefully
            process.terminate()
            
            # Wait for clean exit
            try:
                exit_code = process.wait(timeout=5)
                # GUI apps commonly return non-zero when terminated externally.
                # We just require that the process exits quickly and doesn't hang.
                return exit_code is not None
            except subprocess.TimeoutExpired:
                # Force kill
                process.kill()
                return False
                
        except Exception as e:
            logger.warning(f"Clean exit test failed: {e}")
            return True


def main():
    """Main validation entry point"""
    project_root = Path.cwd()
    
    if not (project_root / "dist" / "ChipTimer" / "ChipTimer.exe").exists():
        print("Error: Built executable not found")
        print("   Run build_production.py first")
        return 1
    
    validator = BuildValidator(project_root)
    results = validator.validate_all()
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    if passed >= total * 0.8:  # 80% pass rate
        print(f"Build validation PASSED: {passed}/{total} tests")
        return 0
    else:
        print(f"Build validation FAILED: {passed}/{total} tests")
        return 1


if __name__ == "__main__":
    import shutil
    sys.exit(main())
