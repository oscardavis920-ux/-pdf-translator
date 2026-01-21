#!/usr/bin/env python3
"""
PDF Translator Backend API Testing
Tests all backend endpoints for the PDF translation application
"""
import requests
import sys
import json
import time
from datetime import datetime
from pathlib import Path
import tempfile
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

class PDFTranslatorTester:
    def __init__(self, base_url="https://documentduo.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details="", error=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {error}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details,
            "error": error,
            "timestamp": datetime.now().isoformat()
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if endpoint else self.api_url
        
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, params=params, timeout=30)
            elif method == 'POST':
                if files:
                    response = requests.post(url, files=files, data=data, params=params, timeout=60)
                else:
                    response = requests.post(url, json=data, params=params, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, timeout=30)

            success = response.status_code == expected_status
            
            if success:
                try:
                    response_data = response.json() if response.content else {}
                    details = f"Status: {response.status_code}, Response: {json.dumps(response_data, indent=2)[:200]}..."
                except:
                    details = f"Status: {response.status_code}, Content-Type: {response.headers.get('content-type', 'unknown')}"
                self.log_test(name, True, details)
                return True, response_data if 'response_data' in locals() else {}
            else:
                error_msg = f"Expected {expected_status}, got {response.status_code}"
                try:
                    error_detail = response.json()
                    error_msg += f" - {error_detail}"
                except:
                    error_msg += f" - {response.text[:200]}"
                self.log_test(name, False, error=error_msg)
                return False, {}

        except Exception as e:
            self.log_test(name, False, error=f"Exception: {str(e)}")
            return False, {}

    def create_test_pdf(self):
        """Create a simple test PDF"""
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        c = canvas.Canvas(temp_file.name, pagesize=letter)
        
        # Add some test content
        c.drawString(100, 750, "Test PDF Document")
        c.drawString(100, 720, "This is a test document for PDF translation.")
        c.drawString(100, 690, "Page 1 content in English.")
        c.drawString(100, 660, "Hello World!")
        c.drawString(100, 630, "Testing OCR and translation functionality.")
        
        # Add a second page
        c.showPage()
        c.drawString(100, 750, "Page 2 of Test Document")
        c.drawString(100, 720, "More content for testing.")
        c.drawString(100, 690, "Thank you for testing!")
        
        c.save()
        temp_file.close()
        return temp_file.name

    def test_root_endpoint(self):
        """Test the root API endpoint"""
        return self.run_test("Root API Endpoint", "GET", "", 200)

    def test_languages_endpoint(self):
        """Test the languages endpoint"""
        success, response = self.run_test("Languages Endpoint", "GET", "languages", 200)
        
        if success and 'languages' in response:
            languages = response['languages']
            expected_langs = ['ja', 'en', 'es', 'zh-cn', 'zh-tw', 'ko', 'th', 'id', 'auto']
            found_codes = [lang['code'] for lang in languages]
            
            missing_langs = [lang for lang in expected_langs if lang not in found_codes]
            if missing_langs:
                self.log_test("Language Completeness Check", False, 
                            error=f"Missing languages: {missing_langs}")
            else:
                self.log_test("Language Completeness Check", True, 
                            f"All {len(expected_langs)} languages present")
        
        return success, response

    def test_pdf_upload(self):
        """Test PDF upload functionality"""
        print("\n📄 Creating test PDF...")
        pdf_path = self.create_test_pdf()
        
        try:
            with open(pdf_path, 'rb') as f:
                files = {'file': ('test_document.pdf', f, 'application/pdf')}
                params = {'source_lang': 'en', 'target_lang': 'es'}
                
                success, response = self.run_test(
                    "PDF Upload", "POST", "upload", 200, 
                    files=files, params=params
                )
                
                if success and 'job_id' in response:
                    job_id = response['job_id']
                    print(f"   📋 Job ID: {job_id}")
                    return success, job_id
                else:
                    return False, None
                    
        except Exception as e:
            self.log_test("PDF Upload", False, error=f"File handling error: {str(e)}")
            return False, None
        finally:
            # Clean up test file
            try:
                Path(pdf_path).unlink()
            except:
                pass

    def test_job_status(self, job_id):
        """Test job status endpoint"""
        if not job_id:
            self.log_test("Job Status Check", False, error="No job ID provided")
            return False, {}
            
        return self.run_test("Job Status Check", "GET", f"job/{job_id}", 200)

    def test_job_polling(self, job_id, max_wait=60):
        """Poll job status until completion or timeout"""
        if not job_id:
            self.log_test("Job Polling", False, error="No job ID provided")
            return False, {}
            
        print(f"\n⏳ Polling job {job_id} for up to {max_wait} seconds...")
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            success, job_data = self.test_job_status(job_id)
            
            if success and 'status' in job_data:
                status = job_data['status']
                progress = job_data.get('progress', 0)
                
                print(f"   Status: {status.upper()} ({progress}%)")
                
                if status == 'completed':
                    self.log_test("Job Completion", True, f"Job completed in {time.time() - start_time:.1f}s")
                    return True, job_data
                elif status == 'failed':
                    error_msg = job_data.get('error_message', 'Unknown error')
                    self.log_test("Job Completion", False, error=f"Job failed: {error_msg}")
                    return False, job_data
                    
            time.sleep(2)  # Wait 2 seconds between polls
            
        self.log_test("Job Polling Timeout", False, error=f"Job did not complete within {max_wait}s")
        return False, {}

    def test_job_pages(self, job_id):
        """Test job pages endpoint"""
        if not job_id:
            self.log_test("Job Pages Check", False, error="No job ID provided")
            return False, {}
            
        return self.run_test("Job Pages Check", "GET", f"job/{job_id}/pages", 200)

    def test_original_pdf_download(self, job_id):
        """Test original PDF download"""
        if not job_id:
            self.log_test("Original PDF Download", False, error="No job ID provided")
            return False
            
        url = f"{self.api_url}/job/{job_id}/pdf/original"
        
        try:
            response = requests.get(url, timeout=30)
            success = response.status_code == 200 and response.headers.get('content-type') == 'application/pdf'
            
            if success:
                self.log_test("Original PDF Download", True, f"PDF size: {len(response.content)} bytes")
            else:
                self.log_test("Original PDF Download", False, 
                            error=f"Status: {response.status_code}, Content-Type: {response.headers.get('content-type')}")
            
            return success
            
        except Exception as e:
            self.log_test("Original PDF Download", False, error=f"Exception: {str(e)}")
            return False

    def test_translated_pdf_download(self, job_id):
        """Test translated PDF download"""
        if not job_id:
            self.log_test("Translated PDF Download", False, error="No job ID provided")
            return False
            
        url = f"{self.api_url}/job/{job_id}/pdf/translated"
        
        try:
            response = requests.get(url, timeout=30)
            success = response.status_code == 200 and response.headers.get('content-type') == 'application/pdf'
            
            if success:
                self.log_test("Translated PDF Download", True, f"PDF size: {len(response.content)} bytes")
            else:
                self.log_test("Translated PDF Download", False, 
                            error=f"Status: {response.status_code}, Content-Type: {response.headers.get('content-type')}")
            
            return success
            
        except Exception as e:
            self.log_test("Translated PDF Download", False, error=f"Exception: {str(e)}")
            return False

    def test_jobs_list(self):
        """Test jobs listing endpoint"""
        return self.run_test("Jobs List", "GET", "jobs", 200)

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting PDF Translator Backend Tests")
        print(f"   Base URL: {self.base_url}")
        print("=" * 60)
        
        # Basic API tests
        self.test_root_endpoint()
        self.test_languages_endpoint()
        self.test_jobs_list()
        
        # Upload and processing tests
        upload_success, job_id = self.test_pdf_upload()
        
        if upload_success and job_id:
            # Test job monitoring
            job_success, job_data = self.test_job_polling(job_id, max_wait=120)
            
            # Test additional endpoints
            self.test_job_pages(job_id)
            self.test_original_pdf_download(job_id)
            
            if job_success and job_data.get('status') == 'completed':
                self.test_translated_pdf_download(job_id)
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print(f"⚠️  {self.tests_run - self.tests_passed} tests failed")
            return 1

def main():
    tester = PDFTranslatorTester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())