#!/usr/bin/env python3
"""
HTTP wrapper for SAP Mock MCP Server
Exposes MCP server functionality via HTTP endpoints
"""

import json
import sys
import sqlite3
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from datetime import datetime

class MCPHTTPHandler(BaseHTTPRequestHandler):
    """HTTP handler that wraps MCP server functionality"""
    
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
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        
        # Health check endpoint
        if path == '/health':
            self._set_headers()
            response = {
                "status": "healthy",
                "server": "sap-mock-server",
                "timestamp": datetime.now().isoformat()
            }
            self.wfile.write(json.dumps(response).encode())
            return
        
        # List tools endpoint
        if path == '/tools':
            self._set_headers()
            tools = [
                {"name": "get_sales_order", "description": "Retrieve sales order details"},
                {"name": "get_error_logs", "description": "Retrieve error logs"},
                {"name": "get_error_details", "description": "Get detailed error information"},
                {"name": "get_order_details", "description": "Get complete order details with items"},
                {"name": "get_customer_info", "description": "Get customer information and credit status"},
                {"name": "get_order_items", "description": "Get order line items"},
                {"name": "check_credit_limit", "description": "Check customer credit limit"},
                {"name": "update_order_status", "description": "Update order status"},
                {"name": "resolve_error", "description": "Resolve an error"},
                {"name": "check_salesforce_opportunity", "description": "Check Salesforce opportunity"},
                {"name": "sync_salesforce_order", "description": "Sync order with Salesforce"},
                {"name": "send_brc_confirmation", "description": "Send BRC confirmation"},
                {"name": "confirm_brc", "description": "Confirm BRC receipt"},
                {"name": "restart_batch_job", "description": "Restart batch job"},
                {"name": "trigger_batch_job", "description": "Trigger batch job execution"},
                {"name": "validate_order_data", "description": "Validate order data"},
                {"name": "get_batch_job_status", "description": "Get batch job status"},
                {"name": "send_notification", "description": "Send notification"},
                {"name": "check_cpq_code_validation", "description": "Validate code discount eligibility via CPQ"},
                {"name": "get_output_history", "description": "Get all output triggers for order (ZCPQ, ZCOV, ZBRC)"},
                {"name": "validate_opportunity_format", "description": "Check opportunity ID format (XX-XXXXXX)"},
                {"name": "verify_code_discount", "description": "Verify code discount applied correctly"},
                {"name": "get_order_change_history", "description": "Get who changed order and when"}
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
            
            # Execute the tool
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
        """Execute MCP tool and return result"""
        conn = sqlite3.connect('mock_sap_data.db')
        cursor = conn.cursor()
        
        try:
            if tool_name == 'get_sales_order':
                order_id = arguments.get('order_id')
                cursor.execute('SELECT * FROM sales_orders WHERE order_id = ?', (order_id,))
                row = cursor.fetchone()
                if row:
                    return {
                        "success": True,
                        "data": {
                            "order_id": row[0],
                            "customer_id": row[1],
                            "order_date": row[2],
                            "status": row[3],
                            "total_amount": row[4],
                            "salesforce_opp_id": row[5]
                        }
                    }
                return {"success": False, "error": "Order not found"}
            
            elif tool_name == 'get_error_logs':
                status = arguments.get('status', 'Open')
                cursor.execute('SELECT * FROM error_logs WHERE UPPER(status) = UPPER(?)', (status,))
                rows = cursor.fetchall()
                errors = []
                for row in rows:
                    errors.append({
                        "error_id": row[0],
                        "order_id": row[1],
                        "error_code": row[2],
                        "error_message": row[3],
                        "timestamp": row[4],
                        "status": row[5]
                    })
                return {"success": True, "data": errors}
            
            elif tool_name == 'update_order_status':
                order_id = arguments.get('order_id')
                new_status = arguments.get('status')
                cursor.execute('UPDATE sales_orders SET status = ? WHERE order_id = ?', 
                             (new_status, order_id))
                conn.commit()
                return {"success": True, "message": f"Order {order_id} updated to {new_status}"}
            
            elif tool_name == 'resolve_error':
                error_id = arguments.get('error_id')
                resolution = arguments.get('resolution', 'Resolved')
                cursor.execute('UPDATE error_logs SET status = ?, resolution = ? WHERE error_id = ?',
                             ('RESOLVED', resolution, error_id))
                conn.commit()
                return {"success": True, "message": f"Error {error_id} resolved"}
            
            elif tool_name == 'check_salesforce_opportunity':
                opp_id = arguments.get('opportunity_id')
                return {
                    "success": True,
                    "data": {
                        "opportunity_id": opp_id,
                        "status": "Closed Won",
                        "amount": 50000,
                        "close_date": "2024-03-15"
                    }
                }
            
            elif tool_name == 'send_brc_confirmation':
                order_id = arguments.get('order_id')
                return {
                    "success": True,
                    "message": f"BRC confirmation sent for order {order_id}",
                    "confirmation_id": f"BRC-{order_id}-001"
                }
            
            elif tool_name == 'restart_batch_job':
                job_id = arguments.get('job_id')
                return {
                    "success": True,
                    "message": f"Batch job {job_id} restarted",
                    "new_run_id": f"{job_id}-RUN-002"
                }
            
            elif tool_name == 'validate_order_data':
                order_id = arguments.get('order_id')
                return {
                    "success": True,
                    "validation": {
                        "order_id": order_id,
                        "is_valid": True,
                        "checks_passed": ["customer_exists", "inventory_available", "pricing_correct"]
                    }
                }
            
            elif tool_name == 'get_batch_job_status':
                job_id = arguments.get('job_id')
                return {
                    "success": True,
                    "data": {
                        "job_id": job_id,
                        "status": "RUNNING",
                        "progress": 75,
                        "start_time": "2024-03-25T10:00:00Z"
                    }
                }
            
            elif tool_name == 'send_notification':
                recipient = arguments.get('recipient')
                message = arguments.get('message')
                return {
                    "success": True,
                    "message": f"Notification sent to {recipient}",
                    "notification_id": "NOTIF-001"
                }
            
            elif tool_name == 'get_error_details':
                error_id = arguments.get('error_id')
                cursor.execute('''
                    SELECT e.*, o.customer_name, o.total_value, o.salesforce_id
                    FROM error_logs e
                    LEFT JOIN sales_orders o ON e.order_number = o.order_number
                    WHERE e.error_id = ?
                ''', (error_id,))
                row = cursor.fetchone()
                if row:
                    return {
                        "success": True,
                        "data": {
                            "error_id": row[0],
                            "error_code": row[1],
                            "error_type": row[2],
                            "severity": row[3],
                            "message": row[4],
                            "order_number": row[5],
                            "customer_id": row[6],
                            "system_source": row[7],
                            "timestamp": row[8],
                            "status": row[9],
                            "resolution_notes": row[10],
                            "resolved_by": row[11],
                            "resolved_at": row[12],
                            "customer_name": row[13],
                            "order_value": row[14],
                            "salesforce_id": row[15]
                        }
                    }
                return {"success": False, "error": "Error not found"}
            
            elif tool_name == 'get_order_details':
                order_number = arguments.get('order_number')
                # Get order header
                cursor.execute('SELECT * FROM sales_orders WHERE order_number = ?', (order_number,))
                order_row = cursor.fetchone()
                if not order_row:
                    return {"success": False, "error": "Order not found"}
                
                # Get order items
                cursor.execute('SELECT * FROM order_items WHERE order_number = ?', (order_number,))
                item_rows = cursor.fetchall()
                
                items = []
                for item in item_rows:
                    items.append({
                        "item_id": item[0],
                        "line_number": item[2],
                        "material_number": item[3],
                        "material_description": item[4],
                        "quantity": item[5],
                        "unit_price": item[6],
                        "total_price": item[7],
                        "delivery_date": item[8],
                        "status": item[9]
                    })
                
                return {
                    "success": True,
                    "data": {
                        "order_number": order_row[0],
                        "customer_id": order_row[1],
                        "customer_name": order_row[2],
                        "order_date": order_row[3],
                        "order_type": order_row[4],
                        "total_value": order_row[5],
                        "currency": order_row[6],
                        "status": order_row[7],
                        "salesforce_id": order_row[8],
                        "quote_number": order_row[9],
                        "po_number": order_row[10],
                        "delivery_status": order_row[11],
                        "billing_status": order_row[12],
                        "payment_status": order_row[13],
                        "created_by": order_row[14],
                        "created_at": order_row[15],
                        "items": items,
                        "item_count": len(items)
                    }
                }
            
            elif tool_name == 'get_customer_info':
                customer_id = arguments.get('customer_id')
                cursor.execute('SELECT * FROM customers WHERE customer_id = ?', (customer_id,))
                row = cursor.fetchone()
                if row:
                    credit_available = row[2] - row[3]  # credit_limit - current_exposure
                    return {
                        "success": True,
                        "data": {
                            "customer_id": row[0],
                            "customer_name": row[1],
                            "credit_limit": row[2],
                            "current_exposure": row[3],
                            "credit_available": credit_available,
                            "credit_utilization_pct": round((row[3] / row[2] * 100), 2) if row[2] > 0 else 0,
                            "payment_terms": row[4],
                            "salesforce_account_id": row[5],
                            "status": row[6],
                            "country": row[7],
                            "region": row[8]
                        }
                    }
                return {"success": False, "error": "Customer not found"}
            
            elif tool_name == 'get_order_items':
                order_number = arguments.get('order_number')
                cursor.execute('SELECT * FROM order_items WHERE order_number = ?', (order_number,))
                rows = cursor.fetchall()
                items = []
                for row in rows:
                    items.append({
                        "item_id": row[0],
                        "order_number": row[1],
                        "line_number": row[2],
                        "material_number": row[3],
                        "material_description": row[4],
                        "quantity": row[5],
                        "unit_price": row[6],
                        "total_price": row[7],
                        "delivery_date": row[8],
                        "status": row[9]
                    })
                return {"success": True, "data": items, "item_count": len(items)}
            
            elif tool_name == 'check_credit_limit':
                customer_id = arguments.get('customer_id')
                order_value = arguments.get('order_value', 0)
                cursor.execute('SELECT credit_limit, current_exposure, customer_name FROM customers WHERE customer_id = ?', (customer_id,))
                row = cursor.fetchone()
                if row:
                    credit_limit = row[0]
                    current_exposure = row[1]
                    customer_name = row[2]
                    credit_available = credit_limit - current_exposure
                    new_exposure = current_exposure + order_value
                    is_approved = new_exposure <= credit_limit
                    
                    return {
                        "success": True,
                        "data": {
                            "customer_id": customer_id,
                            "customer_name": customer_name,
                            "credit_limit": credit_limit,
                            "current_exposure": current_exposure,
                            "credit_available": credit_available,
                            "order_value": order_value,
                            "new_exposure": new_exposure,
                            "is_approved": is_approved,
                            "approval_status": "APPROVED" if is_approved else "REQUIRES_REVIEW",
                            "message": f"Credit check {'passed' if is_approved else 'failed'} for {customer_name}"
                        }
                    }
                return {"success": False, "error": "Customer not found"}
            
            elif tool_name == 'sync_salesforce_order':
                order_number = arguments.get('order_number')
                cursor.execute('SELECT salesforce_id, customer_name, total_value FROM sales_orders WHERE order_number = ?', (order_number,))
                row = cursor.fetchone()
                if row:
                    return {
                        "success": True,
                        "data": {
                            "order_number": order_number,
                            "salesforce_id": row[0],
                            "sync_status": "SUCCESS",
                            "sync_timestamp": datetime.now().isoformat(),
                            "fields_synced": ["status", "total_value", "delivery_date"],
                            "message": f"Order {order_number} synced with Salesforce opportunity {row[0]}"
                        }
                    }
                return {"success": False, "error": "Order not found"}
            
            elif tool_name == 'confirm_brc':
                order_number = arguments.get('order_number')
                confirmation_type = arguments.get('confirmation_type', 'EMAIL')
                return {
                    "success": True,
                    "data": {
                        "order_number": order_number,
                        "confirmation_id": f"BRC-{order_number}-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                        "confirmation_type": confirmation_type,
                        "status": "CONFIRMED",
                        "confirmed_at": datetime.now().isoformat(),
                        "message": f"BRC confirmation received for order {order_number}"
                    }
                }
            
            elif tool_name == 'trigger_batch_job':
                job_id = arguments.get('job_id')
                cursor.execute('SELECT job_name, job_description FROM batch_jobs WHERE job_id = ?', (job_id,))
                row = cursor.fetchone()
                if row:
                    run_id = f"{job_id}-RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    return {
                        "success": True,
                        "data": {
                            "job_id": job_id,
                            "job_name": row[0],
                            "run_id": run_id,
                            "status": "TRIGGERED",
                            "triggered_at": datetime.now().isoformat(),
                            "estimated_duration": "5-10 minutes",
                            "message": f"Batch job {row[0]} triggered successfully"
                        }
                    }
                return {"success": False, "error": "Batch job not found"}
            
            elif tool_name == 'check_cpq_code_validation':
                order_number = arguments.get('order_number')
                code = arguments.get('code', '')
                
                # Simulate CPQ validation
                cursor.execute('SELECT * FROM sales_orders WHERE order_number = ?', (order_number,))
                order_row = cursor.fetchone()
                
                if not order_row:
                    return {"success": False, "error": "Order not found"}
                
                # Check code format (XX-XXXXXX: 2 letters, 6 digits)
                import re
                code_pattern = r'^[A-Z]{2}-\d{6}$'
                is_valid_format = bool(re.match(code_pattern, code))
                
                # Get line items to check material eligibility
                cursor.execute('SELECT material_number, material_description, quantity, unit_price FROM order_items WHERE order_number = ?', (order_number,))
                items = cursor.fetchall()
                
                eligible_items = []
                for item in items:
                    eligible_items.append({
                        "material": item[0],
                        "description": item[1],
                        "quantity": item[2],
                        "unit_price": item[3],
                        "eligible": True,
                        "discount_pct": 10.0
                    })
                
                total_discount = sum(item[2] * item[3] * 0.10 for item in items)
                
                return {
                    "success": True,
                    "data": {
                        "order_number": order_number,
                        "code": code,
                        "is_valid_format": is_valid_format,
                        "cpq_validation_status": "VALID" if is_valid_format else "INVALID_FORMAT",
                        "eligible_items": eligible_items,
                        "total_discount_amount": round(total_discount, 2),
                        "discount_percentage": 10.0,
                        "validation_timestamp": datetime.now().isoformat(),
                        "message": f"Code {code} validation {'passed' if is_valid_format else 'failed'}"
                    }
                }
            
            elif tool_name == 'get_output_history':
                order_number = arguments.get('order_number')
                
                # Simulate output trigger history
                outputs = [
                    {
                        "output_type": "ZCPQ",
                        "description": "CPQ Code Validation",
                        "triggered_at": "2024-03-25T10:15:00Z",
                        "triggered_by": "SYSTEM",
                        "status": "SUCCESS",
                        "result": "Code validated successfully"
                    },
                    {
                        "output_type": "ZCOV",
                        "description": "Code Discount Update",
                        "triggered_at": "2024-03-25T10:15:30Z",
                        "triggered_by": "SYSTEM",
                        "status": "SUCCESS",
                        "result": "Discount applied: 10%"
                    },
                    {
                        "output_type": "ZBRC",
                        "description": "BRC Confirmation",
                        "triggered_at": "2024-03-25T10:16:00Z",
                        "triggered_by": "SYSTEM",
                        "status": "SUCCESS",
                        "result": "BRC confirmation sent"
                    }
                ]
                
                return {
                    "success": True,
                    "data": {
                        "order_number": order_number,
                        "outputs": outputs,
                        "total_outputs": len(outputs),
                        "last_triggered": outputs[-1]["triggered_at"] if outputs else None
                    }
                }
            
            elif tool_name == 'validate_opportunity_format':
                opportunity_id = arguments.get('opportunity_id', '')
                
                # Check format: XX-XXXXXX (2 letters, hyphen, 6 digits)
                import re
                pattern = r'^[A-Z]{2}-\d{6}$'
                is_valid = bool(re.match(pattern, opportunity_id))
                
                # Provide correction suggestion
                suggestion = None
                if not is_valid:
                    # Remove leading zeros
                    cleaned = opportunity_id.strip().lstrip('0')
                    # Check if it has the right structure after cleaning
                    if re.match(r'^[A-Z]{2}-?\d{6}$', cleaned):
                        if '-' not in cleaned:
                            # Add hyphen after 2 letters
                            suggestion = f"{cleaned[:2]}-{cleaned[2:]}"
                        else:
                            suggestion = cleaned
                
                return {
                    "success": True,
                    "data": {
                        "opportunity_id": opportunity_id,
                        "is_valid": is_valid,
                        "expected_format": "XX-XXXXXX (2 letters, hyphen, 6 digits)",
                        "validation_status": "VALID" if is_valid else "INVALID",
                        "suggestion": suggestion,
                        "issues": [] if is_valid else [
                            "Leading zero detected" if opportunity_id.startswith('0') else None,
                            "Missing hyphen" if '-' not in opportunity_id else None,
                            "Invalid format" if not re.match(r'^[A-Z0-9-]+$', opportunity_id) else None
                        ],
                        "message": f"Opportunity ID format is {'valid' if is_valid else 'invalid'}"
                    }
                }
            
            elif tool_name == 'verify_code_discount':
                order_number = arguments.get('order_number')
                
                cursor.execute('SELECT total_value, quote_number FROM sales_orders WHERE order_number = ?', (order_number,))
                order_row = cursor.fetchone()
                
                if not order_row:
                    return {"success": False, "error": "Order not found"}
                
                total_value = order_row[0]
                quote_number = order_row[1]
                
                # Get line items
                cursor.execute('SELECT material_number, quantity, unit_price, total_price FROM order_items WHERE order_number = ?', (order_number,))
                items = cursor.fetchall()
                
                # Calculate expected discount (10% on all items)
                subtotal = sum(item[3] for item in items)
                expected_discount = subtotal * 0.10
                actual_discount = subtotal - total_value
                
                is_correct = abs(expected_discount - actual_discount) < 0.01
                
                return {
                    "success": True,
                    "data": {
                        "order_number": order_number,
                        "quote_number": quote_number,
                        "subtotal": round(subtotal, 2),
                        "expected_discount": round(expected_discount, 2),
                        "actual_discount": round(actual_discount, 2),
                        "discount_percentage": 10.0,
                        "final_amount": round(total_value, 2),
                        "is_correct": is_correct,
                        "verification_status": "PASSED" if is_correct else "FAILED",
                        "discrepancy": round(abs(expected_discount - actual_discount), 2),
                        "message": f"Code discount verification {'passed' if is_correct else 'failed'}"
                    }
                }
            
            elif tool_name == 'get_order_change_history':
                order_number = arguments.get('order_number')
                
                # Simulate change history
                changes = [
                    {
                        "change_id": "CHG-001",
                        "changed_by": "john.doe@biorad.com",
                        "changed_at": "2024-03-25T09:30:00Z",
                        "change_type": "CREATE",
                        "field_changed": "ORDER_CREATED",
                        "old_value": None,
                        "new_value": order_number,
                        "reason": "New order from Salesforce"
                    },
                    {
                        "change_id": "CHG-002",
                        "changed_by": "jane.smith@biorad.com",
                        "changed_at": "2024-03-25T10:00:00Z",
                        "change_type": "UPDATE",
                        "field_changed": "OPPORTUNITY_ID",
                        "old_value": "0123456",
                        "new_value": "OP-123456",
                        "reason": "Corrected opportunity ID format"
                    },
                    {
                        "change_id": "CHG-003",
                        "changed_by": "SYSTEM",
                        "changed_at": "2024-03-25T10:15:00Z",
                        "change_type": "UPDATE",
                        "field_changed": "CODE_DISCOUNT",
                        "old_value": "0.00",
                        "new_value": "5000.00",
                        "reason": "CPQ code validation successful"
                    }
                ]
                
                return {
                    "success": True,
                    "data": {
                        "order_number": order_number,
                        "changes": changes,
                        "total_changes": len(changes),
                        "last_changed_by": changes[-1]["changed_by"],
                        "last_changed_at": changes[-1]["changed_at"]
                    }
                }
            
            else:
                return {"success": False, "error": f"Unknown tool: {tool_name}"}
                
        finally:
            conn.close()
    
    def log_message(self, format, *args):
        """Custom logging"""
        print(f"[{datetime.now().isoformat()}] {format % args}")

def run_server(port=8080):
    """Start the HTTP server"""
    server_address = ('', port)
    httpd = HTTPServer(server_address, MCPHTTPHandler)
    print(f"\n{'='*60}")
    print(f"SAP Mock MCP HTTP Server")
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
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    run_server(port)

# Made with Bob
