"""Hard-coded, production-shaped domain blueprints (14 tool families, 96 modules).
Keywords drive automatic matching; several domains can be merged ("CRM with billing")."""
from __future__ import annotations

from .dsl import C, E, K, R


def _d(key, name, tagline, color, icon, entities, kpis, charts, recent, keywords, secondary=()):
    return {"key": key, "name": name, "tagline": tagline, "brand": {"color": color, "icon": icon}, "entities": entities,
            "dashboard": {"kpis": kpis, "charts": charts, "recent": recent}, "keywords": list(keywords), "secondary": list(secondary)}


crm = _d("crm", "CRM", "Companies, contacts, deals and follow-ups in one pipeline.", "#4f46e5", "handshake", [
    E("companies", ["name:string*s", "industry:enum(Technology|Finance|Healthcare|Retail|Manufacturing|Education|Other)", "size:enum(1-10|11-50|51-200|201-1000|1000+)", "website:url", "phone:phone", "city:string s", "notes:text"],
      group="Sales", icon="building", list_cols=["name", "industry", "size", "city", "phone"]),
    E("contacts", ["name:string*s", "email:email s", "phone:phone", "company_id:ref(companies)", "job_title:string", "source:enum(Website|Referral|Cold call|Event|Social|Partner)", "status:enum(Lead|Prospect|Customer|Inactive)=Lead", "notes:text"],
      group="Sales", icon="users", list_cols=["name", "email", "company_id", "source", "status"]),
    E("deals", ["title:string*s", "company_id:ref(companies)*", "contact_id:ref(contacts)", "value:money", "stage:enum(Prospecting|Qualified|Proposal|Negotiation|Won|Lost)=Prospecting", "probability:percent", "expected_close:date", "owner:string", "notes:text"],
      group="Sales", icon="handshake", kanban="stage", list_cols=["title", "company_id", "value", "stage", "expected_close"]),
    E("activities", ["subject:string*s", "type:enum(Call|Meeting|Email|Task|Demo)", "contact_id:ref(contacts)", "deal_id:ref(deals)", "due_date:datetime", "status:enum(Planned|Done|Cancelled)=Planned", "notes:text"],
      group="Engagement", icon="calendar-check", list_cols=["subject", "type", "contact_id", "due_date", "status"]),
], [K("Companies", "companies"), K("Contacts", "contacts"), K("Open pipeline", "deals", "sum", "value", {"stage": ["Prospecting", "Qualified", "Proposal", "Negotiation"]}, "money"), K("Won revenue", "deals", "sum", "value", {"stage": "Won"}, "money")],
   [C("Deals by stage", "deals", "stage", "bar"), C("Pipeline value by stage", "deals", "stage", "donut", "sum", "value"), C("Contacts by source", "contacts", "source", "donut"), C("Expected closings", "deals", "expected_close", "line", "sum", "value")],
   [R("deals", "Latest deals"), R("activities", "Upcoming activities")],
   ["crm", "customer relationship", "sales pipeline", "leads", "lead management", "deals"], ["contacts", "prospects", "sales team", "follow up", "follow-up", "pipeline"])

billing = _d("billing", "Billing & Invoicing", "Customers, invoices with line items, taxes and payments.", "#0f766e", "receipt", [
    E("customers", ["name:string*s", "email:email s", "phone:phone", "company:string", "tax_id:string", "address:text", "city:string", "currency:enum(INR|USD|EUR|GBP|AED)=INR", "outstanding:money#sum(invoices.customer_id.balance)"],
      group="Billing", icon="users", list_cols=["name", "email", "company", "outstanding"]),
    E("items", ["name:string*s", "sku:string u", "description:text", "unit_price:money*", "tax_rate:percent=18", "unit:enum(Nos|Hours|Days|Kg|Month|Service)=Nos"],
      group="Billing", icon="tag", label="Products & services", singular="Item", list_cols=["name", "sku", "unit_price", "tax_rate", "unit"]),
    E("invoices", ["number:string*su", "customer_id:ref(customers)*", "issue_date:date*=today", "due_date:date", "status:enum(Draft|Sent|Partially paid|Paid|Overdue|Cancelled)=Draft", "subtotal:money#sum(invoice_items.invoice_id.amount)",
                   "tax_amount:money#sum(invoice_items.invoice_id.tax_value)", "total:money@subtotal+tax_amount", "paid:money#sum(payments.invoice_id.amount)", "balance:money@total-paid", "notes:text"],
      group="Billing", icon="receipt", title="number", kanban="status", list_cols=["number", "customer_id", "issue_date", "status", "total", "balance"]),
    E("invoice_items", ["invoice_id:ref(invoices)*c", "item_id:ref(items)", "description:string*s", "quantity:float*=1", "unit_price:money*", "tax_rate:percent=18", "amount:money@quantity*unit_price", "tax_value:money@amount*tax_rate/100"],
      group="Billing", icon="list", title="description", label="Invoice lines", singular="Invoice line", list_cols=["invoice_id", "description", "quantity", "unit_price", "amount"]),
    E("payments", ["invoice_id:ref(invoices)*", "paid_on:date*=today", "amount:money*", "method:enum(UPI|Card|Bank transfer|Cash|Cheque)", "reference:string s", "notes:text"],
      group="Billing", icon="wallet", title="reference", list_cols=["invoice_id", "paid_on", "amount", "method", "reference"]),
    E("expenses", ["description:string*s", "category:enum(Rent|Salaries|Software|Travel|Marketing|Utilities|Other)", "amount:money*", "spent_on:date=today", "vendor:string", "notes:text"],
      group="Accounts", icon="banknote", list_cols=["description", "category", "amount", "spent_on", "vendor"]),
], [K("Invoiced", "invoices", "sum", "total", {}, "money"), K("Collected", "payments", "sum", "amount", {}, "money"), K("Outstanding", "invoices", "sum", "balance", {}, "money"), K("Overdue invoices", "invoices", "count", None, {"status": "Overdue"})],
   [C("Invoices by status", "invoices", "status", "donut"), C("Billing over time", "invoices", "issue_date", "line", "sum", "total"), C("Expenses by category", "expenses", "category", "bar", "sum", "amount"), C("Payments by method", "payments", "method", "donut", "sum", "amount")],
   [R("invoices", "Latest invoices"), R("payments", "Recent payments")],
   ["billing", "invoice", "invoicing", "gst", "accounting", "receipts", "bill", "payments"], ["tax", "quotation", "subscription billing", "accounts receivable"])

erp = _d("erp", "ERP", "Sales, purchasing, inventory, finance and people in one connected system.", "#1d4ed8", "layers", [
    E("customers", ["name:string*s", "email:email s", "phone:phone", "city:string", "credit_limit:money", "status:enum(Active|On hold|Closed)=Active"], group="Sales", icon="users", list_cols=["name", "email", "phone", "city", "status"]),
    E("suppliers", ["name:string*s", "email:email s", "phone:phone", "city:string", "payment_terms:enum(Advance|Net 15|Net 30|Net 60)=Net 30", "rating:int"], group="Purchasing", icon="truck", list_cols=["name", "email", "phone", "payment_terms", "rating"]),
    E("products", ["name:string*s", "sku:string*su", "category:enum(Raw material|Finished goods|Spare parts|Consumable|Service)", "unit_cost:money", "sale_price:money*", "stock_on_hand:int=0", "reorder_level:int=10", "supplier_id:ref(suppliers)"],
      group="Inventory", icon="package", list_cols=["name", "sku", "category", "sale_price", "stock_on_hand", "reorder_level"]),
    E("sales_orders", ["number:string*su", "customer_id:ref(customers)*", "order_date:date*=today", "status:enum(Draft|Confirmed|Shipped|Delivered|Cancelled)=Draft", "total:money#sum(sales_order_lines.order_id.line_total)", "notes:text"],
      group="Sales", icon="shopping-cart", title="number", kanban="status", list_cols=["number", "customer_id", "order_date", "status", "total"]),
    E("sales_order_lines", ["order_id:ref(sales_orders)*c", "product_id:ref(products)*", "quantity:int*=1", "unit_price:money*", "line_total:money@quantity*unit_price"], group="Sales", icon="list", title="product_id", singular="Order line", list_cols=["order_id", "product_id", "quantity", "unit_price", "line_total"]),
    E("purchase_orders", ["number:string*su", "supplier_id:ref(suppliers)*", "order_date:date*=today", "expected_date:date", "status:enum(Draft|Ordered|Received|Cancelled)=Draft", "total:money#sum(purchase_order_lines.order_id.line_total)"],
      group="Purchasing", icon="clipboard-list", title="number", kanban="status", list_cols=["number", "supplier_id", "order_date", "status", "total"]),
    E("purchase_order_lines", ["order_id:ref(purchase_orders)*c", "product_id:ref(products)*", "quantity:int*=1", "unit_cost:money*", "line_total:money@quantity*unit_cost"], group="Purchasing", icon="list", title="product_id", singular="Purchase line", list_cols=["order_id", "product_id", "quantity", "unit_cost", "line_total"]),
    E("stock_moves", ["product_id:ref(products)*", "move_type:enum(In|Out|Adjustment)*", "quantity:int*", "moved_on:date=today", "reference:string s", "notes:text"], group="Inventory", icon="warehouse", title="reference", list_cols=["product_id", "move_type", "quantity", "moved_on", "reference"]),
    E("employees", ["name:string*s", "email:email s", "phone:phone", "department:enum(Sales|Operations|Finance|HR|IT|Warehouse)", "designation:string", "joined_on:date", "salary:money"], group="People", icon="user-check", list_cols=["name", "department", "designation", "email", "joined_on"]),
    E("expenses", ["description:string*s", "category:enum(Travel|Utilities|Salaries|Rent|Maintenance|Other)", "amount:money*", "spent_on:date=today", "approved:bool"], group="Finance", icon="banknote", list_cols=["description", "category", "amount", "spent_on", "approved"]),
], [K("Sales orders", "sales_orders"), K("Sales value", "sales_orders", "sum", "total", {}, "money"), K("Purchase spend", "purchase_orders", "sum", "total", {}, "money"), K("Products", "products")],
   [C("Orders by status", "sales_orders", "status", "donut"), C("Sales over time", "sales_orders", "order_date", "line", "sum", "total"), C("Products by category", "products", "category", "bar"), C("Expenses by category", "expenses", "category", "bar", "sum", "amount")],
   [R("sales_orders", "Latest sales orders"), R("purchase_orders", "Latest purchase orders")],
   ["erp", "enterprise resource planning", "enterprise resource"], ["procurement", "supply chain", "manufacturing", "back office"])

lms = _d("lms", "LMS", "Courses, lessons, learners, assignments and progress tracking.", "#7c3aed", "graduation-cap", [
    E("instructors", ["name:string*s", "email:email s", "expertise:string", "bio:text", "rating:float"], group="Catalog", icon="user", list_cols=["name", "email", "expertise", "rating"]),
    E("courses", ["title:string*s", "instructor_id:ref(instructors)", "category:enum(Programming|Data Science|Business|Design|Languages|Science|Other)", "level:enum(Beginner|Intermediate|Advanced)=Beginner", "price:money", "duration_hours:float", "status:enum(Draft|Published|Archived)=Draft",
                   "lesson_count:int#count(lessons.course_id)", "enrolled:int#count(enrollments.course_id)", "description:text"], group="Catalog", icon="book-open", kanban="status", list_cols=["title", "instructor_id", "category", "level", "lesson_count", "enrolled", "status"]),
    E("lessons", ["course_id:ref(courses)*c", "title:string*s", "position:int=1", "kind:enum(Video|Reading|Quiz|Live session)=Video", "duration_minutes:int", "content_url:url"], group="Catalog", icon="list", list_cols=["course_id", "position", "title", "kind", "duration_minutes"]),
    E("students", ["name:string*s", "email:email s", "phone:phone", "city:string", "joined_on:date=today", "status:enum(Active|Inactive)=Active"], group="Learners", icon="users", list_cols=["name", "email", "city", "joined_on", "status"]),
    E("enrollments", ["student_id:ref(students)*c", "course_id:ref(courses)*c", "enrolled_on:date=today", "progress:percent=0", "status:enum(In progress|Completed|Dropped)=In progress", "grade:string"], group="Learners", icon="clipboard-list", title="grade", list_cols=["student_id", "course_id", "enrolled_on", "progress", "status"]),
    E("assignments", ["course_id:ref(courses)*c", "title:string*s", "due_date:date", "max_score:int=100", "description:text"], group="Assessment", icon="file-text", list_cols=["title", "course_id", "due_date", "max_score"]),
    E("submissions", ["assignment_id:ref(assignments)*c", "student_id:ref(students)*c", "submitted_on:date=today", "score:int", "status:enum(Submitted|Graded|Late|Resubmit)=Submitted", "feedback:text"], group="Assessment", icon="check-circle", title="status", list_cols=["assignment_id", "student_id", "submitted_on", "score", "status"]),
], [K("Students", "students"), K("Published courses", "courses", "count", None, {"status": "Published"}), K("Enrollments", "enrollments"), K("Course revenue potential", "courses", "sum", "price", {}, "money")],
   [C("Enrollments by status", "enrollments", "status", "donut"), C("Courses by category", "courses", "category", "bar"), C("Enrollments over time", "enrollments", "enrolled_on", "line"), C("Submissions by status", "submissions", "status", "bar")],
   [R("enrollments", "Latest enrollments"), R("submissions", "Latest submissions")],
   ["lms", "learning management", "e-learning", "elearning", "online course", "courses platform", "course platform"], ["lessons", "students", "assignments", "quiz", "training platform", "education platform"])

saas = _d("saas", "SaaS Admin", "Tenants, plans, subscriptions, API keys, usage and support.", "#0ea5e9", "cloud", [
    E("plans", ["name:string*su", "price_monthly:money*", "price_yearly:money", "seat_limit:int", "api_limit:int", "features:text", "active:bool=true"], group="Billing", icon="tag", list_cols=["name", "price_monthly", "price_yearly", "seat_limit", "active"]),
    E("organizations", ["name:string*s", "slug:string su", "owner_email:email*s", "plan_id:ref(plans)", "status:enum(Trial|Active|Suspended|Cancelled)=Trial", "country:string", "signup_date:date=today", "member_count:int#count(members.organization_id)"],
      group="Tenants", icon="building", kanban="status", list_cols=["name", "owner_email", "plan_id", "status", "member_count", "signup_date"]),
    E("members", ["organization_id:ref(organizations)*c", "name:string*s", "email:email*s", "role:enum(Owner|Admin|Member|Viewer)=Member", "last_login:datetime", "active:bool=true"], group="Tenants", icon="users", list_cols=["name", "email", "organization_id", "role", "last_login", "active"]),
    E("subscriptions", ["organization_id:ref(organizations)*", "plan_id:ref(plans)*", "status:enum(Trialing|Active|Past due|Cancelled)=Active", "billing_cycle:enum(Monthly|Yearly)=Monthly", "mrr:money", "started_on:date=today", "renews_on:date"],
      group="Billing", icon="credit-card", title="status", list_cols=["organization_id", "plan_id", "status", "billing_cycle", "mrr", "renews_on"]),
    E("api_keys", ["organization_id:ref(organizations)*c", "label:string*s", "key_prefix:string", "created_on:date=today", "last_used:datetime", "revoked:bool=false"], group="Platform", icon="key", title="label", list_cols=["label", "organization_id", "key_prefix", "last_used", "revoked"]),
    E("usage_events", ["organization_id:ref(organizations)*c", "metric:enum(API calls|Storage GB|Seats|Emails sent)*", "quantity:float*", "recorded_on:date=today"], group="Platform", icon="bar-chart", title="metric", list_cols=["organization_id", "metric", "quantity", "recorded_on"]),
    E("feature_flags", ["name:string*su", "description:text", "enabled:bool=false", "rollout_percent:percent=0"], group="Platform", icon="settings", list_cols=["name", "enabled", "rollout_percent"]),
    E("support_tickets", ["subject:string*s", "organization_id:ref(organizations)", "priority:enum(Low|Medium|High|Urgent)=Medium", "status:enum(Open|In progress|Waiting|Resolved)=Open", "description:text"], group="Support", icon="life-buoy", kanban="status", list_cols=["subject", "organization_id", "priority", "status"]),
], [K("Organizations", "organizations"), K("Active subscriptions", "subscriptions", "count", None, {"status": "Active"}), K("MRR", "subscriptions", "sum", "mrr", {"status": "Active"}, "money"), K("Open tickets", "support_tickets", "count", None, {"status": ["Open", "In progress"]})],
   [C("Organizations by status", "organizations", "status", "donut"), C("MRR by plan", "subscriptions", "plan_id", "bar", "sum", "mrr"), C("Signups over time", "organizations", "signup_date", "line"), C("Tickets by priority", "support_tickets", "priority", "bar")],
   [R("organizations", "Newest tenants"), R("support_tickets", "Latest tickets")],
   ["saas platform", "saas tool", "saas tools", "saas product", "saas admin", "multi-tenant", "multitenant", "subscription plans", "subscription platform", "mrr"], ["saas", "tenants", "api keys", "feature flags", "plans and pricing", "usage metering", "b2b platform"])

realestate = _d("realestate", "Real Estate Management", "Properties, units, tenants, leases, rent collection and maintenance.", "#b45309", "building-2", [
    E("owners", ["name:string*s", "email:email s", "phone:phone", "address:text"], group="Portfolio", icon="user", list_cols=["name", "email", "phone"]),
    E("properties", ["name:string*s", "owner_id:ref(owners)", "type:enum(Apartment|Villa|Commercial|Office|Plot|Warehouse)", "address:string s", "city:string s", "status:enum(Available|Occupied|Under maintenance|Sold)=Available", "purchase_price:money", "units_total:int#count(units.property_id)"],
      group="Portfolio", icon="building-2", kanban="status", list_cols=["name", "type", "city", "owner_id", "status", "units_total"]),
    E("units", ["property_id:ref(properties)*c", "unit_number:string*s", "bedrooms:int", "area_sqft:float", "rent:money*", "status:enum(Vacant|Occupied|Reserved|Maintenance)=Vacant"], group="Portfolio", icon="home", title="unit_number", list_cols=["property_id", "unit_number", "bedrooms", "area_sqft", "rent", "status"]),
    E("tenants", ["name:string*s", "email:email s", "phone:phone", "id_proof:string", "occupation:string", "status:enum(Active|Notice period|Moved out)=Active"], group="Leasing", icon="users", list_cols=["name", "email", "phone", "occupation", "status"]),
    E("leases", ["unit_id:ref(units)*", "tenant_id:ref(tenants)*", "start_date:date*=today", "end_date:date*", "monthly_rent:money*", "deposit:money", "status:enum(Active|Expired|Terminated)=Active"], group="Leasing", icon="file-text", title="status", list_cols=["unit_id", "tenant_id", "start_date", "end_date", "monthly_rent", "status"]),
    E("rent_payments", ["lease_id:ref(leases)*", "due_date:date*", "amount_due:money*", "amount_paid:money=0", "paid_on:date", "status:enum(Pending|Paid|Late|Partial)=Pending", "balance:money@amount_due-amount_paid"], group="Finance", icon="wallet", title="status", list_cols=["lease_id", "due_date", "amount_due", "amount_paid", "status", "balance"]),
    E("maintenance_requests", ["property_id:ref(properties)*", "unit_id:ref(units)", "title:string*s", "priority:enum(Low|Medium|High|Emergency)=Medium", "status:enum(Open|Assigned|In progress|Completed)=Open", "cost:money", "reported_on:date=today", "description:text"],
      group="Operations", icon="wrench", kanban="status", list_cols=["title", "property_id", "priority", "status", "cost"]),
    E("agents", ["name:string*s", "email:email s", "phone:phone", "commission_rate:percent=2"], group="Sales", icon="user-check", list_cols=["name", "email", "phone", "commission_rate"]),
    E("listings", ["property_id:ref(properties)*", "title:string*s", "listing_type:enum(Sale|Rent)*", "price:money*", "agent_id:ref(agents)", "status:enum(Draft|Live|Under offer|Closed)=Draft", "description:text"], group="Sales", icon="tag", kanban="status", list_cols=["title", "listing_type", "price", "agent_id", "status"]),
    E("viewings", ["listing_id:ref(listings)*", "visitor_name:string*s", "phone:phone", "scheduled_at:datetime*", "status:enum(Scheduled|Completed|Cancelled|No show)=Scheduled", "feedback:text"], group="Sales", icon="calendar", title="visitor_name", list_cols=["visitor_name", "listing_id", "scheduled_at", "status"]),
], [K("Properties", "properties"), K("Occupied units", "units", "count", None, {"status": "Occupied"}), K("Monthly rent roll", "leases", "sum", "monthly_rent", {"status": "Active"}, "money"), K("Open maintenance", "maintenance_requests", "count", None, {"status": ["Open", "Assigned", "In progress"]})],
   [C("Properties by type", "properties", "type", "donut"), C("Units by status", "units", "status", "bar"), C("Rent collected over time", "rent_payments", "due_date", "line", "sum", "amount_paid"), C("Maintenance by priority", "maintenance_requests", "priority", "bar")],
   [R("leases", "Latest leases"), R("maintenance_requests", "Maintenance queue")],
   ["real estate", "realestate", "property management", "rental management", "tenants", "lease", "landlord"], ["rent", "properties", "listings", "broker", "housing society"])

hrms = _d("hrms", "HR Management", "Employees, attendance, leave, payroll and recruitment.", "#be185d", "user-check", [
    E("departments", ["name:string*su", "head:string", "location:string", "budget:money"], group="Organisation", icon="building", list_cols=["name", "head", "location", "budget"]),
    E("employees", ["name:string*s", "email:email s", "phone:phone", "department_id:ref(departments)", "designation:string s", "employment_type:enum(Full-time|Part-time|Contract|Intern)=Full-time", "joined_on:date", "salary:money", "status:enum(Active|On leave|Resigned)=Active"],
      group="Organisation", icon="users", list_cols=["name", "department_id", "designation", "employment_type", "status"]),
    E("attendance", ["employee_id:ref(employees)*c", "date:date*=today", "check_in:string", "check_out:string", "status:enum(Present|Absent|Half day|Work from home|On leave)=Present"], group="Time", icon="clock", title="status", list_cols=["employee_id", "date", "check_in", "check_out", "status"]),
    E("leave_requests", ["employee_id:ref(employees)*c", "leave_type:enum(Casual|Sick|Earned|Maternity|Unpaid)*", "from_date:date*", "to_date:date*", "days:int", "status:enum(Pending|Approved|Rejected)=Pending", "reason:text"], group="Time", icon="calendar", title="leave_type", kanban="status", list_cols=["employee_id", "leave_type", "from_date", "to_date", "days", "status"]),
    E("payroll", ["employee_id:ref(employees)*c", "month:string*", "basic:money*", "allowances:money=0", "deductions:money=0", "net_pay:money@basic+allowances-deductions", "status:enum(Draft|Processed|Paid)=Draft"], group="Payroll", icon="banknote", title="month", list_cols=["employee_id", "month", "basic", "allowances", "deductions", "net_pay", "status"]),
    E("job_openings", ["title:string*s", "department_id:ref(departments)", "location:string", "openings:int=1", "status:enum(Open|On hold|Closed)=Open", "applicants:int#count(candidates.job_id)", "description:text"], group="Recruitment", icon="briefcase", list_cols=["title", "department_id", "location", "openings", "applicants", "status"]),
    E("candidates", ["job_id:ref(job_openings)*", "name:string*s", "email:email s", "phone:phone", "stage:enum(Applied|Screening|Interview|Offer|Hired|Rejected)=Applied", "expected_salary:money", "notes:text"], group="Recruitment", icon="user", kanban="stage", list_cols=["name", "job_id", "email", "stage", "expected_salary"]),
    E("performance_reviews", ["employee_id:ref(employees)*c", "period:string*", "rating:int*", "reviewer:string", "strengths:text", "improvements:text"], group="Performance", icon="star", title="period", list_cols=["employee_id", "period", "rating", "reviewer"]),
], [K("Employees", "employees"), K("Pending leave", "leave_requests", "count", None, {"status": "Pending"}), K("Net payroll", "payroll", "sum", "net_pay", {}, "money"), K("Open positions", "job_openings", "count", None, {"status": "Open"})],
   [C("Employees by status", "employees", "status", "donut"), C("Attendance by status", "attendance", "status", "bar"), C("Candidates by stage", "candidates", "stage", "bar"), C("Leave by type", "leave_requests", "leave_type", "donut")],
   [R("leave_requests", "Latest leave requests"), R("candidates", "Latest candidates")],
   ["hrms", "hrm", "hr management", "human resource", "payroll", "employee management", "hr portal"], ["attendance", "recruitment", "leave management", "staff", "employees"])

inventory = _d("inventory", "Inventory & Retail", "Products, stock levels, suppliers, warehouses and sales.", "#15803d", "boxes", [
    E("categories", ["name:string*su", "description:text"], group="Catalog", icon="tag", list_cols=["name"]),
    E("suppliers", ["name:string*s", "email:email s", "phone:phone", "city:string", "lead_time_days:int"], group="Catalog", icon="truck", list_cols=["name", "email", "phone", "city", "lead_time_days"]),
    E("warehouses", ["name:string*su", "city:string", "capacity:int", "manager:string"], group="Catalog", icon="warehouse", list_cols=["name", "city", "capacity", "manager"]),
    E("products", ["name:string*s", "sku:string*su", "category_id:ref(categories)", "supplier_id:ref(suppliers)", "cost_price:money", "selling_price:money*", "stock:int=0", "reorder_level:int=10", "stock_value:money@stock*cost_price", "status:enum(Active|Discontinued)=Active"],
      group="Catalog", icon="package", list_cols=["name", "sku", "category_id", "selling_price", "stock", "reorder_level", "status"]),
    E("stock_movements", ["product_id:ref(products)*", "warehouse_id:ref(warehouses)", "movement:enum(Purchase|Sale|Return|Transfer|Adjustment)*", "quantity:int*", "moved_on:date=today", "reference:string s"], group="Operations", icon="repeat", title="reference", list_cols=["product_id", "warehouse_id", "movement", "quantity", "moved_on"]),
    E("sales", ["receipt_no:string*su", "customer_name:string s", "sold_on:date*=today", "payment:enum(Cash|Card|UPI|Credit)", "total:money#sum(sale_lines.sale_id.line_total)"], group="Operations", icon="shopping-cart", title="receipt_no", list_cols=["receipt_no", "customer_name", "sold_on", "payment", "total"]),
    E("sale_lines", ["sale_id:ref(sales)*c", "product_id:ref(products)*", "quantity:int*=1", "unit_price:money*", "line_total:money@quantity*unit_price"], group="Operations", icon="list", title="product_id", singular="Sale line", list_cols=["sale_id", "product_id", "quantity", "unit_price", "line_total"]),
], [K("Products", "products"), K("Stock value", "products", "sum", "stock_value", {}, "money"), K("Sales", "sales", "sum", "total", {}, "money"), K("Suppliers", "suppliers")],
   [C("Products by category", "products", "category_id", "donut"), C("Sales over time", "sales", "sold_on", "line", "sum", "total"), C("Stock movements", "stock_movements", "movement", "bar"), C("Sales by payment", "sales", "payment", "donut", "sum", "total")],
   [R("sales", "Latest sales"), R("stock_movements", "Latest stock movements")],
   ["inventory", "stock management", "warehouse", "retail", "pos", "point of sale", "stock"], ["sku", "reorder", "suppliers", "store management"])

helpdesk = _d("helpdesk", "Helpdesk", "Tickets, agents, customers and a knowledge base.", "#e11d48", "life-buoy", [
    E("customers", ["name:string*s", "email:email*s", "phone:phone", "company:string", "plan:enum(Free|Standard|Premium)=Free"], group="People", icon="users", list_cols=["name", "email", "company", "plan"]),
    E("agents", ["name:string*s", "email:email*s", "team:enum(Support|Billing|Technical|Success)", "active:bool=true"], group="People", icon="user-check", list_cols=["name", "email", "team", "active"]),
    E("tickets", ["subject:string*s", "customer_id:ref(customers)*", "agent_id:ref(agents)", "priority:enum(Low|Medium|High|Urgent)=Medium", "status:enum(New|Open|Pending|Resolved|Closed)=New", "channel:enum(Email|Chat|Phone|Web form)", "due_date:date", "description:text"],
      group="Support", icon="ticket", kanban="status", list_cols=["subject", "customer_id", "agent_id", "priority", "status", "channel"]),
    E("ticket_comments", ["ticket_id:ref(tickets)*c", "author:string*", "internal:bool=false", "message:text*"], group="Support", icon="message-square", title="author", singular="Comment", list_cols=["ticket_id", "author", "internal"]),
    E("kb_articles", ["title:string*s", "category:enum(Getting started|Billing|Troubleshooting|API|Account)", "published:bool=false", "views:int=0", "body:text"], group="Knowledge", icon="book-open", list_cols=["title", "category", "published", "views"]),
], [K("Tickets", "tickets"), K("Open tickets", "tickets", "count", None, {"status": ["New", "Open", "Pending"]}), K("Urgent", "tickets", "count", None, {"priority": "Urgent"}), K("Articles published", "kb_articles", "count", None, {"published": True})],
   [C("Tickets by status", "tickets", "status", "donut"), C("Tickets by priority", "tickets", "priority", "bar"), C("Tickets by channel", "tickets", "channel", "bar"), C("Tickets by agent", "tickets", "agent_id", "bar")],
   [R("tickets", "Latest tickets")],
   ["helpdesk", "help desk", "ticketing", "ticket system", "customer support", "support portal", "service desk"], ["tickets", "knowledge base", "sla"])

projects = _d("projects", "Project Management", "Projects, tasks board, milestones, team and time tracking.", "#2563eb", "folder-kanban", [
    E("team_members", ["name:string*s", "email:email s", "role:enum(Manager|Developer|Designer|QA|Analyst)", "hourly_rate:money", "active:bool=true"], group="Team", icon="users", list_cols=["name", "email", "role", "hourly_rate", "active"]),
    E("projects", ["name:string*s", "client:string s", "manager_id:ref(team_members)", "status:enum(Planning|Active|On hold|Completed)=Planning", "start_date:date", "due_date:date", "budget:money", "task_count:int#count(tasks.project_id)", "hours_logged:float#sum(time_entries.project_id.hours)", "description:text"],
      group="Work", icon="folder-kanban", kanban="status", list_cols=["name", "client", "manager_id", "status", "due_date", "task_count", "budget"]),
    E("tasks", ["project_id:ref(projects)*c", "title:string*s", "assignee_id:ref(team_members)", "status:enum(Backlog|To do|In progress|Review|Done)=To do", "priority:enum(Low|Medium|High|Critical)=Medium", "due_date:date", "estimate_hours:float", "description:text"],
      group="Work", icon="check-circle", kanban="status", list_cols=["title", "project_id", "assignee_id", "priority", "status", "due_date"]),
    E("milestones", ["project_id:ref(projects)*c", "name:string*s", "due_date:date", "status:enum(Pending|Reached|Missed)=Pending"], group="Work", icon="flag", list_cols=["name", "project_id", "due_date", "status"]),
    E("time_entries", ["task_id:ref(tasks)", "project_id:ref(projects)*c", "member_id:ref(team_members)*", "logged_on:date=today", "hours:float*", "note:string"], group="Time", icon="clock", title="note", list_cols=["project_id", "member_id", "logged_on", "hours", "note"]),
], [K("Active projects", "projects", "count", None, {"status": "Active"}), K("Open tasks", "tasks", "count", None, {"status": ["Backlog", "To do", "In progress", "Review"]}), K("Hours logged", "time_entries", "sum", "hours"), K("Budget", "projects", "sum", "budget", {}, "money")],
   [C("Tasks by status", "tasks", "status", "bar"), C("Projects by status", "projects", "status", "donut"), C("Hours by project", "time_entries", "project_id", "bar", "sum", "hours"), C("Tasks by priority", "tasks", "priority", "donut")],
   [R("tasks", "Latest tasks"), R("projects", "Projects")],
   ["project management", "task management", "kanban", "sprint", "project tracker", "project tracking"], ["tasks", "milestones", "time tracking", "timesheet", "agile"])

clinic = _d("clinic", "Clinic & Hospital Management", "Patients, doctors, appointments, prescriptions, lab tests and billing.", "#0891b2", "stethoscope", [
    E("doctors", ["name:string*s", "specialization:enum(General|Cardiology|Orthopedics|Pediatrics|Dermatology|Gynecology|ENT|Neurology)", "email:email s", "phone:phone", "consultation_fee:money", "available:bool=true"], group="Staff", icon="stethoscope", list_cols=["name", "specialization", "phone", "consultation_fee", "available"]),
    E("patients", ["name:string*s", "age:int", "gender:enum(Male|Female|Other)", "phone:phone s", "email:email", "blood_group:enum(A+|A-|B+|B-|O+|O-|AB+|AB-)", "address:text", "registered_on:date=today"], group="Patients", icon="users", list_cols=["name", "age", "gender", "phone", "registered_on"]),
    E("appointments", ["patient_id:ref(patients)*", "doctor_id:ref(doctors)*", "scheduled_at:datetime*", "reason:string s", "status:enum(Scheduled|Checked in|Completed|Cancelled|No show)=Scheduled", "notes:text"], group="Care", icon="calendar-check", title="reason", kanban="status", list_cols=["patient_id", "doctor_id", "scheduled_at", "reason", "status"]),
    E("prescriptions", ["patient_id:ref(patients)*", "doctor_id:ref(doctors)*", "issued_on:date=today", "diagnosis:string s", "medicines:text*", "advice:text"], group="Care", icon="pill", title="diagnosis", list_cols=["patient_id", "doctor_id", "issued_on", "diagnosis"]),
    E("lab_tests", ["patient_id:ref(patients)*", "test_name:string*s", "ordered_on:date=today", "status:enum(Ordered|Sample collected|Reported)=Ordered", "result:text", "price:money"], group="Care", icon="flask-conical", title="test_name", list_cols=["patient_id", "test_name", "ordered_on", "status", "price"]),
    E("bills", ["patient_id:ref(patients)*", "billed_on:date=today", "consultation:money=0", "medicines:money=0", "tests:money=0", "total:money@consultation+medicines+tests", "status:enum(Pending|Paid|Insurance claim)=Pending"], group="Billing", icon="receipt", title="status", list_cols=["patient_id", "billed_on", "total", "status"]),
], [K("Patients", "patients"), K("Today's pipeline", "appointments", "count", None, {"status": ["Scheduled", "Checked in"]}), K("Billed", "bills", "sum", "total", {}, "money"), K("Doctors available", "doctors", "count", None, {"available": True})],
   [C("Appointments by status", "appointments", "status", "donut"), C("Doctors by specialization", "doctors", "specialization", "bar"), C("Billing over time", "bills", "billed_on", "line", "sum", "total"), C("Lab tests by status", "lab_tests", "status", "bar")],
   [R("appointments", "Upcoming appointments"), R("patients", "New patients")],
   ["clinic", "hospital", "patient management", "medical", "healthcare management", "doctor appointment"], ["patients", "prescriptions", "opd", "pharmacy"])

school = _d("school", "School Management", "Students, teachers, classes, attendance, fees and exam results.", "#ea580c", "graduation-cap", [
    E("teachers", ["name:string*s", "email:email s", "phone:phone", "subject:string", "joined_on:date", "status:enum(Active|On leave|Left)=Active"], group="People", icon="user", list_cols=["name", "subject", "email", "phone", "status"]),
    E("classes", ["name:string*su", "section:string", "teacher_id:ref(teachers)", "room:string", "strength:int#count(students.class_id)"], group="Academics", icon="book-open", list_cols=["name", "section", "teacher_id", "room", "strength"]),
    E("students", ["name:string*s", "roll_no:string*su", "class_id:ref(classes)", "gender:enum(Male|Female|Other)", "dob:date", "guardian_name:string", "guardian_phone:phone", "address:text", "status:enum(Active|Transferred|Passed out)=Active"], group="People", icon="users", list_cols=["name", "roll_no", "class_id", "guardian_phone", "status"]),
    E("attendance", ["student_id:ref(students)*c", "date:date*=today", "status:enum(Present|Absent|Late|Leave)=Present", "remarks:string"], group="Academics", icon="check-circle", title="status", list_cols=["student_id", "date", "status", "remarks"]),
    E("fees", ["student_id:ref(students)*c", "term:enum(Term 1|Term 2|Term 3|Annual)*", "amount:money*", "paid:money=0", "due_date:date", "balance:money@amount-paid", "status:enum(Pending|Partial|Paid)=Pending"], group="Finance", icon="wallet", title="term", list_cols=["student_id", "term", "amount", "paid", "balance", "status"]),
    E("exams", ["name:string*s", "class_id:ref(classes)", "exam_date:date", "max_marks:int=100", "kind:enum(Unit test|Midterm|Final)"], group="Academics", icon="clipboard-list", list_cols=["name", "class_id", "exam_date", "max_marks", "kind"]),
    E("results", ["exam_id:ref(exams)*c", "student_id:ref(students)*c", "subject:string*", "marks:int*", "grade:enum(A+|A|B|C|D|F)"], group="Academics", icon="award", title="subject", list_cols=["exam_id", "student_id", "subject", "marks", "grade"]),
], [K("Students", "students"), K("Teachers", "teachers"), K("Fees collected", "fees", "sum", "paid", {}, "money"), K("Fees pending", "fees", "sum", "balance", {}, "money")],
   [C("Fee status", "fees", "status", "donut"), C("Attendance", "attendance", "status", "bar"), C("Students by class", "students", "class_id", "bar"), C("Results by grade", "results", "grade", "bar")],
   [R("students", "New admissions"), R("fees", "Recent fees")],
   ["school management", "school erp", "school", "student management", "college management", "college", "university", "college erp"], ["students", "teachers", "classes", "fees", "exam", "academic", "attendance"])

ecommerce = _d("ecommerce", "E-commerce Admin", "Catalog, customers, orders with line items, coupons and reviews.", "#9333ea", "shopping-cart", [
    E("categories", ["name:string*su", "description:text"], group="Catalog", icon="tag", list_cols=["name"]),
    E("products", ["name:string*s", "sku:string*su", "category_id:ref(categories)", "price:money*", "stock:int=0", "status:enum(Draft|Live|Out of stock)=Live", "description:text"], group="Catalog", icon="package", list_cols=["name", "sku", "category_id", "price", "stock", "status"]),
    E("customers", ["name:string*s", "email:email*s", "phone:phone", "city:string", "joined_on:date=today", "marketing_opt_in:bool=true"], group="Customers", icon="users", list_cols=["name", "email", "city", "joined_on"]),
    E("orders", ["number:string*su", "customer_id:ref(customers)*", "ordered_on:date*=today", "status:enum(Pending|Paid|Packed|Shipped|Delivered|Returned|Cancelled)=Pending", "subtotal:money#sum(order_items.order_id.line_total)", "discount:money=0", "shipping:money=0", "total:money@subtotal-discount+shipping", "payment:enum(UPI|Card|COD|Wallet)"],
      group="Orders", icon="shopping-cart", title="number", kanban="status", list_cols=["number", "customer_id", "ordered_on", "status", "payment", "total"]),
    E("order_items", ["order_id:ref(orders)*c", "product_id:ref(products)*", "quantity:int*=1", "unit_price:money*", "line_total:money@quantity*unit_price"], group="Orders", icon="list", title="product_id", singular="Order item", list_cols=["order_id", "product_id", "quantity", "unit_price", "line_total"]),
    E("coupons", ["code:string*su", "discount_percent:percent*", "valid_until:date", "active:bool=true", "times_used:int=0"], group="Marketing", icon="percent", title="code", list_cols=["code", "discount_percent", "valid_until", "active", "times_used"]),
    E("reviews", ["product_id:ref(products)*c", "customer_id:ref(customers)", "rating:int*", "comment:text", "approved:bool=false"], group="Customers", icon="star", title="rating", list_cols=["product_id", "customer_id", "rating", "approved"]),
], [K("Orders", "orders"), K("Revenue", "orders", "sum", "total", {}, "money"), K("Customers", "customers"), K("Live products", "products", "count", None, {"status": "Live"})],
   [C("Orders by status", "orders", "status", "donut"), C("Revenue over time", "orders", "ordered_on", "line", "sum", "total"), C("Products by category", "products", "category_id", "bar"), C("Revenue by payment", "orders", "payment", "bar", "sum", "total")],
   [R("orders", "Latest orders")],
   ["ecommerce", "e-commerce", "online store", "webshop", "shopify", "marketplace", "online shop"], ["order management", "catalog", "cart", "coupons", "orders", "storefront"])

hotel = _d("hotel", "Hotel Management", "Rooms, guests, bookings, services and housekeeping.", "#a16207", "hotel", [
    E("room_types", ["name:string*su", "base_rate:money*", "capacity:int", "amenities:text"], group="Rooms", icon="bed", list_cols=["name", "base_rate", "capacity"]),
    E("rooms", ["number:string*su", "room_type_id:ref(room_types)*", "floor:int", "status:enum(Available|Occupied|Cleaning|Maintenance)=Available"], group="Rooms", icon="key", title="number", kanban="status", list_cols=["number", "room_type_id", "floor", "status"]),
    E("guests", ["name:string*s", "email:email s", "phone:phone s", "id_proof:string", "country:string", "vip:bool=false"], group="Guests", icon="users", list_cols=["name", "email", "phone", "country", "vip"]),
    E("bookings", ["guest_id:ref(guests)*", "room_id:ref(rooms)*", "check_in:date*", "check_out:date*", "nights:int", "rate:money*", "services_total:money#sum(service_orders.booking_id.amount)", "total:money@nights*rate+services_total", "status:enum(Reserved|Checked in|Checked out|Cancelled)=Reserved"],
      group="Front desk", icon="calendar-check", title="status", kanban="status", list_cols=["guest_id", "room_id", "check_in", "check_out", "status", "total"]),
    E("service_orders", ["booking_id:ref(bookings)*c", "service:enum(Room service|Laundry|Spa|Airport pickup|Minibar)*", "ordered_on:date=today", "amount:money*"], group="Front desk", icon="concierge-bell", title="service", list_cols=["booking_id", "service", "ordered_on", "amount"]),
    E("housekeeping", ["room_id:ref(rooms)*", "task:enum(Cleaning|Turndown|Deep clean|Repair)*", "assigned_to:string", "status:enum(Pending|In progress|Done)=Pending", "scheduled_on:date=today"], group="Operations", icon="sparkles", title="task", list_cols=["room_id", "task", "assigned_to", "status", "scheduled_on"]),
], [K("Rooms", "rooms"), K("Occupied", "rooms", "count", None, {"status": "Occupied"}), K("Active bookings", "bookings", "count", None, {"status": ["Reserved", "Checked in"]}), K("Revenue", "bookings", "sum", "total", {}, "money")],
   [C("Rooms by status", "rooms", "status", "donut"), C("Bookings by status", "bookings", "status", "bar"), C("Revenue over time", "bookings", "check_in", "line", "sum", "total"), C("Service revenue", "service_orders", "service", "bar", "sum", "amount")],
   [R("bookings", "Latest bookings")],
   ["hotel", "hospitality", "room booking", "guest house", "resort", "booking management"], ["rooms", "guests", "front desk", "housekeeping"])


cro = _d("cro", "Landing Page & Conversion Optimization Engine", "Diagnose visitor drop-off, generate page variants and test them against business outcomes.", "#e8590c", "trending-up", [
    E("sites", ["name:string*s", "domain:url*", "industry:enum(SaaS|E-commerce|Education|Real estate|Finance|Healthcare|Travel|Other)", "goal:enum(Qualified leads|Purchases|Sign-ups|Bookings)=Qualified leads", "monthly_traffic:int", "ga4_property:string", "gtm_container:string",
                 "crm:enum(HubSpot|Salesforce|Zoho|None)=None", "cms:enum(WordPress|Webflow|Shopify|Next.js|Custom)", "status:enum(Connected|Needs setup|Paused)=Needs setup", "pages_tracked:int#count(pages.site_id)", "notes:text"],
      group="Sites & data", icon="globe", list_cols=["name", "domain", "goal", "monthly_traffic", "status", "pages_tracked"]),
    E("pages", ["site_id:ref(sites)*", "url:url*s", "title:string s", "page_type:enum(Landing|Product|Pricing|Checkout|Sign-up|Blog)=Landing", "load_time_s:float", "word_count:int", "cta_count:int", "form_fields:int", "mobile_score:int", "ux_score:int", "last_crawled:date=today", "status:enum(Queued|Crawled|Analysed)=Queued"],
      group="Sites & data", icon="file-text", title="title", list_cols=["site_id", "title", "page_type", "load_time_s", "ux_score", "status"]),
    E("funnels", ["site_id:ref(sites)*", "name:string*s", "goal_event:enum(form_submit|purchase|sign_up|booking)=form_submit", "steps_entered:int#sum(funnel_steps.funnel_id.visitors)", "steps_completed:int#sum(funnel_steps.funnel_id.completions)", "notes:text"],
      group="Funnel analysis", icon="filter", list_cols=["name", "site_id", "goal_event"]),
    E("funnel_steps", ["funnel_id:ref(funnels)*c", "step_order:int*", "name:string*s", "visitors:int*", "completions:int*", "drop_off_rate:percent@(visitors-completions)/visitors*100"],
      group="Funnel analysis", icon="list", list_cols=["funnel_id", "step_order", "name", "visitors", "completions", "drop_off_rate"], sort="step_order"),
    E("diagnoses", ["page_id:ref(pages)*", "issue_type:enum(Weak headline|Unclear offer|Slow load|Long form|Weak CTA|Trust gap|Mobile UX|Pricing friction)*", "severity:enum(Low|Medium|High|Critical)=Medium", "est_uplift:percent", "evidence:text", "recommendation:text",
                    "found_by:enum(Conversion Diagnostician|Funnel Analyst|Manual)=Conversion Diagnostician", "status:enum(Open|In experiment|Resolved|Dismissed)=Open"],
      group="Diagnosis", icon="stethoscope", title="issue_type", kanban="status", list_cols=["page_id", "issue_type", "severity", "est_uplift", "status"]),
    E("variants", ["page_id:ref(pages)*", "name:string*s", "kind:enum(Control|Headline|Offer|CTA|Layout|Form|Full page)=Headline", "headline:string", "subheadline:string", "cta_text:string", "offer:string", "copy:text",
                   "generated_by:enum(Page Generator|Manual)=Page Generator", "status:enum(Draft|Approved|Live|Paused|Rejected)=Draft", "approved_by:string", "publish_target:enum(CMS|Next.js route|GTM)=CMS", "published_at:datetime"],
      group="Page variants", icon="layout", kanban="status", list_cols=["name", "page_id", "kind", "cta_text", "status", "publish_target"]),
    E("experiments", ["name:string*s", "site_id:ref(sites)*", "page_id:ref(pages)*", "hypothesis:text", "primary_metric:enum(Qualified leads|Purchases|Contribution profit|Sign-ups)=Qualified leads", "traffic_split:int=50", "min_sample:int=1000", "confidence_target:percent=95",
                      "start_date:date=today", "end_date:date", "status:enum(Draft|Running|Winner found|No winner|Stopped)=Draft", "total_visitors:int#sum(experiment_arms.experiment_id.visitors)", "total_conversions:int#sum(experiment_arms.experiment_id.conversions)",
                      "total_revenue:money#sum(experiment_arms.experiment_id.revenue)"],
      group="Experiments", icon="flask", kanban="status", list_cols=["name", "page_id", "primary_metric", "status", "total_visitors", "total_conversions"]),
    E("experiment_arms", ["experiment_id:ref(experiments)*c", "variant_id:ref(variants)*", "is_control:bool=false", "visitors:int*", "conversions:int*", "qualified_leads:int", "revenue:money", "cost:money", "conv_rate:percent@conversions/visitors*100", "control_conv_rate:percent",
                          "uplift:percent@(conv_rate-control_conv_rate)/control_conv_rate*100", "revenue_per_visitor:money@revenue/visitors", "profit:money@revenue-cost", "confidence:percent"],
      group="Experiments", icon="split", title="variant_id", singular="Arm", label="Experiment arms", list_cols=["experiment_id", "variant_id", "visitors", "conversions", "conv_rate", "uplift", "confidence"]),
    E("leads", ["name:string*s", "email:email s", "company:string", "site_id:ref(sites)", "variant_id:ref(variants)", "source:enum(Google Ads|Meta Ads|LinkedIn|Email|Organic|Direct)", "campaign:string", "quality_score:int", "status:enum(New|Qualified|Disqualified|Won|Lost)=New",
                "deal_value:money", "created_on:date=today", "crm_synced:bool=false"],
      group="Leads & attribution", icon="user-plus", kanban="status", list_cols=["name", "source", "variant_id", "quality_score", "status", "deal_value"]),
    E("conversion_events", ["site_id:ref(sites)*", "event_name:enum(page_view|cta_click|form_start|form_submit|lead_qualified|purchase)*", "variant_id:ref(variants)", "channel:enum(Google Ads|Meta Ads|LinkedIn|Email|Organic|Direct)", "attribution_model:enum(Last click|First click|Linear|Data-driven)=Last click",
                            "value:money", "occurred_on:datetime"],
      group="Leads & attribution", icon="activity", title="event_name", list_cols=["event_name", "site_id", "variant_id", "channel", "attribution_model", "value", "occurred_on"]),
    E("agent_runs", ["agent:enum(Funnel Analyst|Conversion Diagnostician|Page Generator|Experiment Designer|Statistical Evaluator|Optimization Agent)*", "site_id:ref(sites)", "input_summary:text", "output_summary:text", "status:enum(Queued|Running|Done|Needs review|Failed)=Queued",
                     "duration_s:int", "run_at:datetime", "approved:bool=false"],
      group="Agents & controls", icon="bot", title="agent", list_cols=["agent", "site_id", "status", "duration_s", "run_at", "approved"]),
    E("publish_controls", ["site_id:ref(sites)*", "rule:enum(Require human approval|Auto-publish winners|Cap traffic to new variants|Pause on conversion drop)*", "threshold:int", "enabled:bool=true", "owner:string", "notes:text"],
      group="Agents & controls", icon="shield-check", title="rule", label="Publishing controls", singular="Publishing control", list_cols=["site_id", "rule", "threshold", "enabled", "owner"]),
], [K("Live experiments", "experiments", "count", None, {"status": "Running"}), K("Open issues", "diagnoses", "count", None, {"status": "Open"}), K("Qualified leads", "leads", "count", None, {"status": ["Qualified", "Won"]}), K("Revenue from tests", "experiment_arms", "sum", "revenue", {}, "money")],
   [C("Experiments by status", "experiments", "status", "donut"), C("Issues by type", "diagnoses", "issue_type", "bar"), C("Leads by source", "leads", "source", "bar"), C("Conversion events over time", "conversion_events", "occurred_on", "line"),
    C("Variants by status", "variants", "status", "donut"), C("Revenue by variant", "experiment_arms", "variant_id", "bar", "sum", "revenue")],
   [R("experiments", "Latest experiments"), R("diagnoses", "Newest findings")],
   ["landing page", "landing pages", "landing-page", "conversion optimization", "conversion optimisation", "conversion rate optimization", "cro", "a/b testing", "ab testing", "split testing", "conversion engine", "conversion optimization engine"],
   ["experiment", "experiments", "funnel", "conversion rate", "variants", "headline", "copy testing", "ga4", "gtm", "lead quality", "attribution", "drop-off", "optimization", "optimisation"])

DOMAIN_DEFS = {d["key"]: d for d in (crm, billing, erp, lms, saas, realestate, hrms, inventory, helpdesk, projects, clinic, school, ecommerce, hotel, cro)}
