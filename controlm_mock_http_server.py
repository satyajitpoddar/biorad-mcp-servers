#!/usr/bin/env python3
"""
HTTP wrapper for Control-M Mock MCP Server
Exposes MCP server functionality via HTTP endpoints
"""

import json
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from datetime import datetime

class ControlMHTTPHandler(BaseHTTPRequestHandler):
    """HTTP handler for Control-M mock server"""
    
    def _set_headers(self, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_OPTIONS(self):
        """Handle CORS preflight"""
        self._set_headers()
    
    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/health':
            self._set_headers()
            response = {
                "status": "healthy",
                "server": "controlm-mock-server",
                "timestamp": datetime.now().isoformat()
            }
            self.wfile.write(json.dumps(response).encode())
            return
        
        if self.path == '/tools':
            self._set_headers()
            tools = [
                {"name": "get_job_status", "description": "Get batch job status"},
                {"name": "restart_job", "description": "Restart a batch job"},
                {"name": "get_job_log", "description": "Get job execution log"},
                {"name": "list_jobs", "description": "List all batch jobs"},
                {"name": "hold_job", "description": "Hold a job"},
                {"name": "release_job", "description": "Release a held job"},
                {"name": "kill_job", "description": "Kill a running job"},
                {"name": "get_job_output", "description": "Get job output"}
            ]
            self.wfile.write(json.dumps({"tools": tools}).encode())
            return
        
        self._set_headers(404)
        self.wfile.write(json.dumps({"error": "Not found"}).encode())
    
    def do_POST(self):
        """Handle POST requests - tool execution"""
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        
        # Parse URL path to get tool name
        parsed_path = urlparse(self.path)
        path_parts = parsed_path.path.strip('/').split('/')
        
        # Tool name can be in URL path (/tools/tool_name) or in request body
        tool_name = "unknown"
        if len(path_parts) >= 2 and path_parts[0] == 'tools':
            tool_name = path_parts[1]
        
        try:
            request_data = json.loads(post_data.decode()) if post_data else {}
            
            # If tool name not in URL, check request body
            if tool_name == "unknown":
                tool_name = request_data.get('tool', 'unknown')
            
            # Arguments can be in 'arguments' field or directly in request
            arguments = request_data.get('arguments', request_data)
            
            result = self._execute_tool(tool_name, arguments)
            
            self._set_headers()
            self.wfile.write(json.dumps(result).encode())
            
        except Exception as e:
            self._set_headers(500)
            error_response = {
                "error": str(e),
                "tool": tool_name
            }
            self.wfile.write(json.dumps(error_response).encode())
    
    def _execute_tool(self, tool_name, arguments):
        """Execute Control-M tool and return result"""
        job_id = arguments.get('job_id', 'JOB001')
        
        if tool_name == 'get_job_status':
            return {
                "success": True,
                "data": {
                    "job_id": job_id,
                    "status": "RUNNING",
                    "start_time": "2024-03-25T10:00:00Z",
                    "progress": 65,
                    "estimated_completion": "2024-03-25T11:30:00Z"
                }
            }
        
        elif tool_name == 'restart_job':
            return {
                "success": True,
                "message": f"Job {job_id} restarted successfully",
                "new_run_id": f"{job_id}-RUN-002",
                "start_time": datetime.now().isoformat()
            }
        
        elif tool_name == 'get_job_log':
            return {
                "success": True,
                "data": {
                    "job_id": job_id,
                    "log": "Job started at 10:00:00\nProcessing 1000 records\nCompleted 650 records\nJob running..."
                }
            }
        
        elif tool_name == 'list_jobs':
            return {
                "success": True,
                "data": [
                    {"job_id": "JOB001", "name": "SAP_OTC_BATCH", "status": "RUNNING", "progress": 65},
                    {"job_id": "JOB002", "name": "INVOICE_PROCESS", "status": "COMPLETED", "progress": 100},
                    {"job_id": "JOB003", "name": "DATA_SYNC", "status": "FAILED", "progress": 45},
                    {"job_id": "JOB004", "name": "REPORT_GEN", "status": "WAITING", "progress": 0}
                ]
            }
        
        elif tool_name == 'hold_job':
            return {
                "success": True,
                "message": f"Job {job_id} has been held",
                "previous_status": "RUNNING",
                "current_status": "HELD"
            }
        
        elif tool_name == 'release_job':
            return {
                "success": True,
                "message": f"Job {job_id} has been released",
                "previous_status": "HELD",
                "current_status": "RUNNING"
            }
        
        elif tool_name == 'kill_job':
            return {
                "success": True,
                "message": f"Job {job_id} has been killed",
                "previous_status": "RUNNING",
                "current_status": "KILLED",
                "kill_time": datetime.now().isoformat()
            }
        
        elif tool_name == 'get_job_output':
            return {
                "success": True,
                "data": {
                    "job_id": job_id,
                    "output": "Processing started\nRecords processed: 650/1000\nCurrent status: Running\nNo errors detected"
                }
            }
        
        else:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}",
                "available_tools": ["get_job_status", "restart_job", "get_job_log", "list_jobs", "hold_job", "release_job", "kill_job", "get_job_output"]
            }
    
    def log_message(self, format, *args):
        """Custom logging"""
        print(f"[{datetime.now().isoformat()}] {format % args}")

def run_server(port=8081):
    """Start the HTTP server"""
    server_address = ('', port)
    httpd = HTTPServer(server_address, ControlMHTTPHandler)
    print(f"\n{'='*60}")
    print(f"Control-M Mock MCP HTTP Server")
    print(f"{'='*60}")
    print(f"Server running on: http://localhost:{port}")
    print(f"Health check:      http://localhost:{port}/health")
    print(f"Tools list:        http://localhost:{port}/tools")
    print(f"Execute tool:      POST to http://localhost:{port}/execute")
    print(f"{'='*60}")
    print(f"\nPress Ctrl+C to stop\n")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\nShutting down server...")
        httpd.shutdown()

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8081
    run_server(port)

# Made with Bob
