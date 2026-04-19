# Test Coverage Audit
## Project Type Detection
- README explicitly declares project type at top: `Project Type: Fullstack Web Application` (`README.md:3`).
- Final project type used for this audit: **fullstack**.

## Backend Endpoint Inventory
- `DELETE /admin/users/<user_id>` (backend/blueprints/admin_bp.py:256)
- `DELETE /inspections/items/<item_id>` (backend/blueprints/inspection_bp.py:205)
- `GET /` (backend/blueprints/dashboard_bp.py:19)
- `GET /admin/audit` (backend/blueprints/admin_bp.py:573)
- `GET /admin/permissions/simulate` (backend/blueprints/admin_bp.py:468)
- `GET /admin/roles` (backend/blueprints/admin_bp.py:345)
- `GET /admin/roles/<role_id>` (backend/blueprints/admin_bp.py:404)
- `GET /admin/roles/create` (backend/blueprints/admin_bp.py:355)
- `GET /admin/rollcall-reasons` (backend/blueprints/admin_bp.py:530)
- `GET /admin/users` (backend/blueprints/admin_bp.py:45)
- `GET /admin/users/<user_id>` (backend/blueprints/admin_bp.py:141)
- `GET /admin/users/<user_id>/sessions` (backend/blueprints/admin_bp.py:288)
- `GET /admin/users/create` (backend/blueprints/admin_bp.py:73)
- `GET /auth/change-password` (backend/blueprints/auth_bp.py:146)
- `GET /auth/login` (backend/blueprints/auth_bp.py:20)
- `GET /auth/logout` (backend/blueprints/auth_bp.py:72)
- `GET /auth/totp-setup` (backend/blueprints/auth_bp.py:109)
- `GET /auth/totp-verify` (backend/blueprints/auth_bp.py:84)
- `GET /clubs/` (backend/blueprints/club_bp.py:25)
- `GET /clubs/<id>` (backend/blueprints/club_bp.py:94)
- `GET /clubs/<id>/blacklist` (backend/blueprints/club_bp.py:221)
- `GET /clubs/<id>/departments` (backend/blueprints/club_bp.py:174)
- `GET /clubs/<id>/members` (backend/blueprints/club_bp.py:286)
- `GET /clubs/create` (backend/blueprints/club_bp.py:47)
- `GET /dashboard/` (backend/blueprints/dashboard_bp.py:20)
- `GET /finance/` (backend/blueprints/finance_bp.py:42)
- `GET /finance/entry` (backend/blueprints/finance_bp.py:79)
- `GET /finance/invoices` (backend/blueprints/finance_bp.py:211)
- `GET /finance/invoices/create` (backend/blueprints/finance_bp.py:231)
- `GET /import/` (backend/blueprints/import_bp.py:24)
- `GET /import/export-clubs` (backend/blueprints/import_bp.py:156)
- `GET /import/export-members` (backend/blueprints/import_bp.py:126)
- `GET /import/history` (backend/blueprints/import_bp.py:109)
- `GET /import/upload` (backend/blueprints/import_bp.py:39)
- `GET /inspections/` (backend/blueprints/inspection_bp.py:32)
- `GET /inspections/cycles` (backend/blueprints/inspection_bp.py:254)
- `GET /inspections/cycles/create` (backend/blueprints/inspection_bp.py:266)
- `GET /inspections/records` (backend/blueprints/inspection_bp.py:339)
- `GET /inspections/records/<record_id>` (backend/blueprints/inspection_bp.py:393)
- `GET /inspections/records/<record_id>/conduct` (backend/blueprints/inspection_bp.py:422)
- `GET /inspections/templates` (backend/blueprints/inspection_bp.py:33)
- `GET /inspections/templates/` (backend/blueprints/inspection_bp.py:34)
- `GET /inspections/templates/<template_id>` (backend/blueprints/inspection_bp.py:97)
- `GET /inspections/templates/create` (backend/blueprints/inspection_bp.py:53)
- `GET /inspections/versions/<version_id>/items` (backend/blueprints/inspection_bp.py:143)
- `GET /members/` (backend/blueprints/member_bp.py:26)
- `GET /members/<id>` (backend/blueprints/member_bp.py:87)
- `GET /members/create` (backend/blueprints/member_bp.py:46)
- `GET /platform/tenants` (backend/blueprints/platform_bp.py:24)
- `GET /platform/tenants/<tenant_id>` (backend/blueprints/platform_bp.py:74)
- `GET /platform/tenants/create` (backend/blueprints/platform_bp.py:38)
- `GET /remediation/` (backend/blueprints/remediation_bp.py:42)
- `GET /remediation/<task_id>` (backend/blueprints/remediation_bp.py:91)
- `GET /reports/` (backend/blueprints/report_bp.py:24)
- `GET /reports/building-trends` (backend/blueprints/report_bp.py:45)
- `GET /reports/club-trends` (backend/blueprints/report_bp.py:117)
- `GET /reports/deficiencies` (backend/blueprints/report_bp.py:79)
- `GET /reports/export/csv` (backend/blueprints/report_bp.py:146)
- `GET /reports/export/pdf` (backend/blueprints/report_bp.py:167)
- `GET /reports/export/zip` (backend/blueprints/report_bp.py:132)
- `GET /reports/floor-trends` (backend/blueprints/report_bp.py:99)
- `GET /risk/cases` (backend/blueprints/risk_bp.py:127)
- `GET /risk/cases/<case_id>` (backend/blueprints/risk_bp.py:176)
- `GET /risk/cases/<case_id>/timeline` (backend/blueprints/risk_bp.py:285)
- `GET /risk/events` (backend/blueprints/risk_bp.py:30)
- `GET /risk/events/<event_id>` (backend/blueprints/risk_bp.py:103)
- `GET /risk/events/create` (backend/blueprints/risk_bp.py:49)
- `GET /rollcall/` (backend/blueprints/rollcall_bp.py:20)
- `GET /rollcall/floor/<floor_id>` (backend/blueprints/rollcall_bp.py:46)
- `GET /rollcall/history` (backend/blueprints/rollcall_bp.py:184)
- `POST /admin/permissions/simulate` (backend/blueprints/admin_bp.py:485)
- `POST /admin/roles/<role_id>/permissions` (backend/blueprints/admin_bp.py:429)
- `POST /admin/roles/create` (backend/blueprints/admin_bp.py:355)
- `POST /admin/rollcall-reasons` (backend/blueprints/admin_bp.py:541)
- `POST /admin/sessions/<session_id>/revoke` (backend/blueprints/admin_bp.py:304)
- `POST /admin/users/<user_id>/reset-password` (backend/blueprints/admin_bp.py:199)
- `POST /admin/users/<user_id>/unlock` (backend/blueprints/admin_bp.py:228)
- `POST /admin/users/<user_id>/update` (backend/blueprints/admin_bp.py:157)
- `POST /admin/users/create` (backend/blueprints/admin_bp.py:73)
- `POST /auth/change-password` (backend/blueprints/auth_bp.py:146)
- `POST /auth/delete-account` (backend/blueprints/auth_bp.py:173)
- `POST /auth/login` (backend/blueprints/auth_bp.py:20)
- `POST /auth/logout` (backend/blueprints/auth_bp.py:72)
- `POST /auth/totp-enable` (backend/blueprints/auth_bp.py:126)
- `POST /auth/totp-verify` (backend/blueprints/auth_bp.py:84)
- `POST /clubs/<id>/blacklist` (backend/blueprints/club_bp.py:239)
- `POST /clubs/<id>/departments` (backend/blueprints/club_bp.py:190)
- `POST /clubs/<id>/update` (backend/blueprints/club_bp.py:131)
- `POST /clubs/create` (backend/blueprints/club_bp.py:47)
- `POST /finance/entry` (backend/blueprints/finance_bp.py:79)
- `POST /finance/entry/<entry_id>/reverse` (backend/blueprints/finance_bp.py:179)
- `POST /finance/invoices/create` (backend/blueprints/finance_bp.py:231)
- `POST /import/commit/<job_id>` (backend/blueprints/import_bp.py:90)
- `POST /import/preview` (backend/blueprints/import_bp.py:53)
- `POST /inspections/cycles/create` (backend/blueprints/inspection_bp.py:266)
- `POST /inspections/records/<record_id>/finalize` (backend/blueprints/inspection_bp.py:507)
- `POST /inspections/records/<record_id>/items/<item_id>/score` (backend/blueprints/inspection_bp.py:452)
- `POST /inspections/records/<record_id>/reinspect` (backend/blueprints/inspection_bp.py:532)
- `POST /inspections/records/start` (backend/blueprints/inspection_bp.py:353)
- `POST /inspections/templates/<template_id>/versions` (backend/blueprints/inspection_bp.py:114)
- `POST /inspections/templates/create` (backend/blueprints/inspection_bp.py:53)
- `POST /inspections/versions/<version_id>/items` (backend/blueprints/inspection_bp.py:162)
- `POST /inspections/versions/<version_id>/publish` (backend/blueprints/inspection_bp.py:230)
- `POST /members/<id>/memberships` (backend/blueprints/member_bp.py:149)
- `POST /members/<id>/memberships/<membership_id>/confirm` (backend/blueprints/member_bp.py:197)
- `POST /members/<id>/memberships/<membership_id>/leave` (backend/blueprints/member_bp.py:226)
- `POST /members/<id>/tags` (backend/blueprints/member_bp.py:250)
- `POST /members/<id>/update` (backend/blueprints/member_bp.py:120)
- `POST /members/create` (backend/blueprints/member_bp.py:46)
- `POST /platform/tenants/<tenant_id>/toggle` (backend/blueprints/platform_bp.py:92)
- `POST /platform/tenants/create` (backend/blueprints/platform_bp.py:38)
- `POST /remediation/<task_id>/note` (backend/blueprints/remediation_bp.py:154)
- `POST /remediation/<task_id>/status` (backend/blueprints/remediation_bp.py:112)
- `POST /risk/cases/<case_id>/evidence` (backend/blueprints/risk_bp.py:254)
- `POST /risk/cases/<case_id>/transition` (backend/blueprints/risk_bp.py:211)
- `POST /risk/cases/create` (backend/blueprints/risk_bp.py:146)
- `POST /risk/events/create` (backend/blueprints/risk_bp.py:49)
- `POST /rollcall/floor/<floor_id>/submit` (backend/blueprints/rollcall_bp.py:105)

## API Test Mapping Table
| Endpoint | Covered | Test type | Test files | Evidence |
|---|---|---|---|---|
| `DELETE /admin/users/<user_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserActions.test_delete_user_redirects (L136) |
| `DELETE /inspections/items/<item_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionItemDelete.test_delete_nonexistent_item_returns_error (L168) |
| `GET /` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py | backend/tests/api/test_auth_endpoints.py::TestProtectedRoutes.test_dashboard_requires_auth (L76)<br>backend/tests/api/test_auth_endpoints.py::TestProtectedRoutes.test_dashboard_accessible_when_authed (L80) |
| `GET /admin/audit` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py | backend/tests/api/test_admin_endpoints.py::TestAuditLog.test_view_audit_log (L37) |
| `GET /admin/permissions/simulate` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py | backend/tests/api/test_admin_endpoints.py::TestPermissionSimulation.test_simulation_page (L27)<br>backend/tests/api/test_admin_endpoints.py::TestPermissionSimulation.test_standard_user_denied (L31) |
| `GET /admin/roles` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py | backend/tests/api/test_admin_endpoints.py::TestAdminRoles.test_list_roles (L21) |
| `GET /admin/roles/<role_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_roles_create_page_renders_200 (L145)<br>backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_role_detail_renders_200 (L150)<br>+1 additional hit(s) |
| `GET /admin/roles/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_roles_create_page_renders_200 (L145)<br>backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_standard_user_denied_from_role_create (L183) |
| `GET /admin/rollcall-reasons` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestRollcallReasons.test_list_rollcall_reasons_renders_200 (L189)<br>backend/tests/api/test_extended_admin_endpoints.py::TestRollcallReasons.test_unauthenticated_redirects (L201) |
| `GET /admin/users` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py<br>backend/tests/api/test_rbac_enforcement.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_admin_endpoints.py::TestAdminUsers.test_list_users (L7)<br>backend/tests/api/test_admin_endpoints.py::TestAdminUsers.test_standard_user_denied (L15)<br>+9 additional hit(s) |
| `GET /admin/users/<user_id>` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py<br>backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_admin_endpoints.py::TestAdminUsers.test_create_user_page (L11)<br>backend/tests/api/test_extended_admin_endpoints.py::TestUserDetail.test_user_detail_renders_200 (L25)<br>+3 additional hit(s) |
| `GET /admin/users/<user_id>/sessions` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserSessions.test_user_sessions_renders_200 (L43)<br>backend/tests/api/test_extended_admin_endpoints.py::TestUserSessions.test_unauthenticated_redirects (L47) |
| `GET /admin/users/create` | yes | true no-mock HTTP | backend/tests/api/test_admin_endpoints.py | backend/tests/api/test_admin_endpoints.py::TestAdminUsers.test_create_user_page (L11) |
| `GET /auth/change-password` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py | backend/tests/api/test_auth_endpoints.py::TestChangePassword.test_change_password_page (L54) |
| `GET /auth/login` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py<br>backend/tests/e2e/test_login_flow.py<br>backend/tests/unit/test_frontend_templates.py<br>backend/tests/unit/test_htmx_attributes.py | backend/tests/api/test_auth_endpoints.py::TestLogin.test_login_page_renders (L7)<br>backend/tests/e2e/test_login_flow.py::TestLoginFlow.test_full_login_flow (L9)<br>+23 additional hit(s) |
| `GET /auth/logout` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestLogout.test_logout_get_redirects_to_login (L35)<br>backend/tests/api/test_extended_auth_endpoints.py::TestLogout.test_logout_clears_cookie (L39)<br>+1 additional hit(s) |
| `GET /auth/totp-setup` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestTOTPSetup.test_totp_setup_renders_200 (L49)<br>backend/tests/api/test_extended_auth_endpoints.py::TestTOTPSetup.test_totp_setup_requires_auth (L53)<br>+3 additional hit(s) |
| `GET /auth/totp-verify` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestTOTPVerify.test_totp_verify_get_redirects_without_pending_2fa (L95)<br>backend/tests/api/test_extended_auth_endpoints.py::TestTOTPVerify.test_totp_verify_unauthenticated_redirects (L107) |
| `GET /clubs/` | yes | true no-mock HTTP | backend/tests/api/test_club_endpoints.py<br>backend/tests/api/test_full_120_coverage.py<br>backend/tests/e2e/test_security_matrix.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_club_endpoints.py::TestClubs.test_list_clubs (L7)<br>backend/tests/api/test_club_endpoints.py::TestClubs.test_standard_user_can_view_clubs (L15)<br>+5 additional hit(s) |
| `GET /clubs/<id>` | yes | true no-mock HTTP | backend/tests/api/test_club_endpoints.py<br>backend/tests/e2e/test_security_matrix.py | backend/tests/api/test_club_endpoints.py::TestClubs.test_create_club_page (L11)<br>backend/tests/e2e/test_security_matrix.py::TestCrossTenantIsolation.test_cannot_access_tenant_b_club_by_id (L204) |
| `GET /clubs/<id>/blacklist` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_club_blacklist_renders_200 (L35) |
| `GET /clubs/<id>/departments` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_club_departments_renders_200 (L27)<br>backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_unauthenticated_club_detail_redirects (L67) |
| `GET /clubs/<id>/members` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_club_members_renders_200 (L31) |
| `GET /clubs/create` | yes | true no-mock HTTP | backend/tests/api/test_club_endpoints.py | backend/tests/api/test_club_endpoints.py::TestClubs.test_create_club_page (L11) |
| `GET /dashboard/` | yes | true no-mock HTTP | backend/tests/unit/test_frontend_templates.py | backend/tests/unit/test_frontend_templates.py::TestHTMXResponseContract.test_unauthenticated_redirect_lands_on_login (L150)<br>backend/tests/unit/test_frontend_templates.py::TestAuthenticatedTemplates.test_dashboard_renders_200 (L171)<br>+7 additional hit(s) |
| `GET /finance/` | yes | true no-mock HTTP | backend/tests/api/test_finance_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_finance_endpoints.py::TestFinanceLedger.test_view_ledger (L7)<br>backend/tests/api/test_finance_endpoints.py::TestFinanceLedger.test_standard_user_cannot_view_finance (L15)<br>+2 additional hit(s) |
| `GET /finance/entry` | yes | true no-mock HTTP | backend/tests/api/test_finance_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_finance_endpoints.py::TestFinanceLedger.test_create_entry_page (L11)<br>backend/tests/unit/test_frontend_templates.py::TestAuthenticatedTemplates.test_finance_entry_page_renders_200 (L207)<br>+1 additional hit(s) |
| `GET /finance/invoices` | yes | true no-mock HTTP | backend/tests/api/test_extended_finance_endpoints.py | backend/tests/api/test_extended_finance_endpoints.py::TestInvoiceCreate.test_list_invoices_page_renders_200 (L32) |
| `GET /finance/invoices/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_finance_endpoints.py | backend/tests/api/test_extended_finance_endpoints.py::TestInvoiceCreate.test_create_invoice_page_renders_200 (L28)<br>backend/tests/api/test_extended_finance_endpoints.py::TestInvoiceCreate.test_unauthenticated_redirects (L73)<br>+1 additional hit(s) |
| `GET /import/` | yes | true no-mock HTTP | backend/tests/unit/test_frontend_templates.py | backend/tests/unit/test_frontend_templates.py::TestAuthenticatedTemplates.test_import_upload_page_renders_200 (L231)<br>backend/tests/unit/test_frontend_templates.py::TestFormStructure.test_import_form_has_file_input (L271)<br>+1 additional hit(s) |
| `GET /import/export-clubs` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestImportExports.test_export_clubs_returns_200 (L121) |
| `GET /import/export-members` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestImportExports.test_export_members_returns_200 (L117)<br>backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestImportExports.test_export_requires_auth (L125)<br>+1 additional hit(s) |
| `GET /import/history` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestImportExports.test_import_history_renders_200 (L113) |
| `GET /import/upload` | yes | true no-mock HTTP | backend/tests/api/test_import_endpoints.py | backend/tests/api/test_import_endpoints.py::TestCSVImport.test_upload_page (L8)<br>backend/tests/api/test_import_endpoints.py::TestCSVImport.test_standard_user_cannot_import (L24) |
| `GET /inspections/` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionListPage.test_inspections_index_renders_200 (L47)<br>backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionListPage.test_unauthenticated_redirects (L55) |
| `GET /inspections/cycles` | yes | true no-mock HTTP | backend/tests/api/test_inspection_endpoints.py | backend/tests/api/test_inspection_endpoints.py::TestInspectionCycles.test_list_cycles (L33) |
| `GET /inspections/cycles/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionCyclesExtended.test_cycles_create_page_renders_200 (L118)<br>backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionCyclesExtended.test_unauthenticated_cycle_create_redirects (L130) |
| `GET /inspections/records` | yes | true no-mock HTTP | backend/tests/api/test_inspection_endpoints.py<br>backend/tests/api/test_rbac_enforcement.py<br>backend/tests/api/test_tenant_isolation.py<br>backend/tests/e2e/test_security_matrix.py | backend/tests/api/test_inspection_endpoints.py::TestInspectionRecords.test_list_records (L27)<br>backend/tests/api/test_rbac_enforcement.py::TestRBACEnforcement.test_standard_user_can_view_inspections (L15)<br>+2 additional hit(s) |
| `GET /inspections/records/<record_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionRecordsExtended.test_record_detail_nonexistent_redirects (L144) |
| `GET /inspections/records/<record_id>/conduct` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionRecordsExtended.test_record_conduct_nonexistent_redirects (L148) |
| `GET /inspections/templates` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py<br>backend/tests/api/test_inspection_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionListPage.test_templates_slash_renders_200 (L51)<br>backend/tests/api/test_inspection_endpoints.py::TestInspectionTemplates.test_list_templates (L7)<br>+1 additional hit(s) |
| `GET /inspections/templates/` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py<br>backend/tests/api/test_inspection_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionListPage.test_templates_slash_renders_200 (L51)<br>backend/tests/api/test_inspection_endpoints.py::TestInspectionTemplates.test_list_templates (L7)<br>+1 additional hit(s) |
| `GET /inspections/templates/<template_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py<br>backend/tests/api/test_inspection_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateDetail.test_template_detail_renders_200 (L63)<br>backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateDetail.test_nonexistent_template_returns_404_or_redirect (L67)<br>+2 additional hit(s) |
| `GET /inspections/templates/create` | yes | true no-mock HTTP | backend/tests/api/test_inspection_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_inspection_endpoints.py::TestInspectionTemplates.test_create_template_page (L11)<br>backend/tests/unit/test_frontend_templates.py::TestFormStructure.test_inspection_template_create_has_form (L265) |
| `GET /inspections/versions/<version_id>/items` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateVersions.test_get_version_items_renders (L86) |
| `GET /members/` | yes | true no-mock HTTP | backend/tests/api/test_full_120_coverage.py<br>backend/tests/api/test_member_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_full_120_coverage.py::TestMembersNoTrailingSlash.test_members_no_slash_renders_200 (L79)<br>backend/tests/api/test_full_120_coverage.py::TestMembersNoTrailingSlash.test_members_no_slash_requires_auth (L83)<br>+5 additional hit(s) |
| `GET /members/<id>` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberList.test_list_with_search (L39)<br>backend/tests/api/test_member_endpoints.py::TestMemberCreate.test_create_page_renders_200 (L53)<br>+4 additional hit(s) |
| `GET /members/create` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberCreate.test_create_page_renders_200 (L53)<br>backend/tests/api/test_member_endpoints.py::TestMemberCreate.test_unauthenticated_create_redirects (L69) |
| `GET /platform/tenants` | yes | true no-mock HTTP | backend/tests/api/test_platform_endpoints.py<br>backend/tests/e2e/test_roadmap_verification.py | backend/tests/api/test_platform_endpoints.py::TestPlatformTenants.test_tenants_list_renders_200 (L7)<br>backend/tests/api/test_platform_endpoints.py::TestPlatformTenants.test_unauthenticated_redirects (L15)<br>+4 additional hit(s) |
| `GET /platform/tenants/<tenant_id>` | yes | true no-mock HTTP | backend/tests/api/test_platform_endpoints.py | backend/tests/api/test_platform_endpoints.py::TestPlatformTenants.test_tenant_create_page_renders_200 (L11)<br>backend/tests/api/test_platform_endpoints.py::TestPlatformTenantDetail.test_tenant_detail_renders_200 (L46)<br>+2 additional hit(s) |
| `GET /platform/tenants/create` | yes | true no-mock HTTP | backend/tests/api/test_platform_endpoints.py | backend/tests/api/test_platform_endpoints.py::TestPlatformTenants.test_tenant_create_page_renders_200 (L11) |
| `GET /remediation/` | yes | true no-mock HTTP | backend/tests/api/test_remediation_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_remediation_endpoints.py::TestRemediation.test_list_tasks (L7)<br>backend/tests/api/test_remediation_endpoints.py::TestRemediation.test_unauthorized_user_can_view (L12)<br>+1 additional hit(s) |
| `GET /remediation/<task_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestRemediationDetail.test_remediation_detail_nonexistent_redirects (L91)<br>backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestRemediationDetail.test_unauthenticated_remediation_detail_redirects (L103) |
| `GET /reports/` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py<br>backend/tests/e2e/test_security_matrix.py | backend/tests/api/test_report_endpoints.py::TestReportIndex.test_index_renders_200 (L7)<br>backend/tests/api/test_report_endpoints.py::TestReportIndex.test_unauthenticated_redirects (L11)<br>+2 additional hit(s) |
| `GET /reports/building-trends` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestBuildingTrends.test_renders_200 (L21)<br>backend/tests/api/test_report_endpoints.py::TestBuildingTrends.test_htmx_returns_fragment (L29)<br>+1 additional hit(s) |
| `GET /reports/club-trends` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestClubTrends.test_renders_200 (L70)<br>backend/tests/api/test_report_endpoints.py::TestClubTrends.test_unauthenticated_redirects (L74) |
| `GET /reports/deficiencies` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestDeficiencies.test_renders_200 (L42)<br>backend/tests/api/test_report_endpoints.py::TestDeficiencies.test_unauthenticated_redirects (L50) |
| `GET /reports/export/csv` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestReportExports.test_export_csv_returns_200_and_csv_content_type (L80)<br>backend/tests/api/test_report_endpoints.py::TestReportExports.test_export_requires_auth (L99)<br>+1 additional hit(s) |
| `GET /reports/export/pdf` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestReportExports.test_export_pdf_returns_200_and_pdf_content_type (L89) |
| `GET /reports/export/zip` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestReportExports.test_export_zip_returns_200_and_zip_content_type (L94) |
| `GET /reports/floor-trends` | yes | true no-mock HTTP | backend/tests/api/test_report_endpoints.py | backend/tests/api/test_report_endpoints.py::TestFloorTrends.test_renders_200 (L56)<br>backend/tests/api/test_report_endpoints.py::TestFloorTrends.test_unauthenticated_redirects (L64) |
| `GET /risk/cases` | yes | true no-mock HTTP | backend/tests/api/test_risk_endpoints.py | backend/tests/api/test_risk_endpoints.py::TestCases.test_list_cases (L21) |
| `GET /risk/cases/<case_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py | backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseDetail.test_case_detail_renders_200 (L96)<br>backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseDetail.test_nonexistent_case_redirects_or_404 (L100) |
| `GET /risk/cases/<case_id>/timeline` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py | backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseDetail.test_case_timeline_renders_200 (L106)<br>backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseDetail.test_nonexistent_case_timeline_redirects (L110) |
| `GET /risk/events` | yes | true no-mock HTTP | backend/tests/api/test_risk_endpoints.py<br>backend/tests/e2e/test_security_matrix.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_risk_endpoints.py::TestRiskEvents.test_list_events (L7)<br>backend/tests/api/test_risk_endpoints.py::TestRiskEvents.test_standard_user_can_view_events (L15)<br>+3 additional hit(s) |
| `GET /risk/events/<event_id>` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py<br>backend/tests/api/test_risk_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_extended_risk_endpoints.py::TestRiskEventDetail.test_event_detail_renders_200 (L53)<br>backend/tests/api/test_extended_risk_endpoints.py::TestRiskEventDetail.test_nonexistent_event_redirects_or_404 (L57)<br>+5 additional hit(s) |
| `GET /risk/events/create` | yes | true no-mock HTTP | backend/tests/api/test_risk_endpoints.py<br>backend/tests/unit/test_frontend_templates.py | backend/tests/api/test_risk_endpoints.py::TestRiskEvents.test_create_event_page (L11)<br>backend/tests/unit/test_frontend_templates.py::TestAuthenticatedTemplates.test_risk_event_create_renders_200 (L215)<br>+2 additional hit(s) |
| `GET /rollcall/` | yes | true no-mock HTTP | backend/tests/unit/test_frontend_templates.py | backend/tests/unit/test_frontend_templates.py::TestAuthenticatedTemplates.test_rollcall_renders_200 (L227) |
| `GET /rollcall/floor/<floor_id>` | yes | true no-mock HTTP | backend/tests/e2e/test_security_matrix.py | backend/tests/e2e/test_security_matrix.py::TestCrossTenantIsolation.test_cannot_access_tenant_b_room_by_id (L197) |
| `GET /rollcall/history` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestRollcallHistory.test_rollcall_history_renders_200 (L77)<br>backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestRollcallHistory.test_unauthenticated_redirects (L81) |
| `POST /admin/permissions/simulate` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestPermissionSimulation.test_simulate_post_returns_result (L211) |
| `POST /admin/roles/<role_id>/permissions` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_assign_permissions_to_role (L175) |
| `POST /admin/roles/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_create_role_missing_name_returns_422 (L154)<br>backend/tests/api/test_extended_admin_endpoints.py::TestRoleManagement.test_create_role_with_name_succeeds (L162) |
| `POST /admin/rollcall-reasons` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py<br>backend/tests/e2e/test_roadmap_verification.py | backend/tests/api/test_extended_admin_endpoints.py::TestRollcallReasons.test_create_rollcall_reason_succeeds (L193)<br>backend/tests/e2e/test_roadmap_verification.py::TestADM01_ReasonCRUD.test_create_rollcall_reason (L272) |
| `POST /admin/sessions/<session_id>/revoke` | yes | true no-mock HTTP | backend/tests/e2e/test_v2_verification.py<br>backend/tests/e2e/test_v3_verification.py | backend/tests/e2e/test_v2_verification.py::TestISO02_SessionOracleFix.test_cross_tenant_session_lookup_returns_generic_response (L130)<br>backend/tests/e2e/test_v3_verification.py::TestISO03_BlindRevoke.test_nonexistent_id_and_cross_tenant_id_same_response (L194)<br>+1 additional hit(s) |
| `POST /admin/users/<user_id>/reset-password` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserActions.test_reset_password_redirects (L121) |
| `POST /admin/users/<user_id>/unlock` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserActions.test_unlock_user_redirects (L129) |
| `POST /admin/users/<user_id>/update` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserUpdate.test_update_user_redirects (L100)<br>backend/tests/api/test_extended_admin_endpoints.py::TestUserUpdate.test_update_nonexistent_user (L111) |
| `POST /admin/users/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_admin_endpoints.py | backend/tests/api/test_extended_admin_endpoints.py::TestUserCreate.test_create_user_missing_fields_returns_422 (L53)<br>backend/tests/api/test_extended_admin_endpoints.py::TestUserCreate.test_create_user_with_valid_data_succeeds (L61)<br>+2 additional hit(s) |
| `POST /auth/change-password` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py | backend/tests/api/test_auth_endpoints.py::TestChangePassword.test_change_password_success (L58)<br>backend/tests/api/test_auth_endpoints.py::TestChangePassword.test_change_password_mismatch (L66) |
| `POST /auth/delete-account` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestDeleteAccount.test_delete_account_redirects_to_login (L113)<br>backend/tests/api/test_extended_auth_endpoints.py::TestDeleteAccount.test_delete_account_requires_auth (L120)<br>+1 additional hit(s) |
| `POST /auth/login` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py<br>backend/tests/e2e/test_login_flow.py<br>backend/tests/unit/test_frontend_templates.py<br>backend/tests/unit/test_htmx_attributes.py | backend/tests/api/test_auth_endpoints.py::TestLogin.test_successful_login (L12)<br>backend/tests/api/test_auth_endpoints.py::TestLogin.test_failed_login (L20)<br>+9 additional hit(s) |
| `POST /auth/logout` | yes | true no-mock HTTP | backend/tests/api/test_auth_endpoints.py | backend/tests/api/test_auth_endpoints.py::TestLogout.test_logout_clears_session (L44)<br>backend/tests/api/test_auth_endpoints.py::TestLogout.test_logout_redirects_to_login (L48) |
| `POST /auth/totp-enable` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestTOTPEnable.test_totp_enable_missing_code_returns_422 (L64)<br>backend/tests/api/test_extended_auth_endpoints.py::TestTOTPEnable.test_totp_enable_wrong_code_returns_422 (L74) |
| `POST /auth/totp-verify` | yes | true no-mock HTTP | backend/tests/api/test_extended_auth_endpoints.py | backend/tests/api/test_extended_auth_endpoints.py::TestTOTPVerify.test_totp_verify_post_missing_code_returns_422 (L99) |
| `POST /clubs/<id>/blacklist` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_add_blacklist_entry (L59) |
| `POST /clubs/<id>/departments` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_add_department_to_club (L51) |
| `POST /clubs/<id>/update` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestClubDetailOps.test_club_update_redirects (L39) |
| `POST /clubs/create` | yes | true no-mock HTTP | backend/tests/api/test_club_endpoints.py | backend/tests/api/test_club_endpoints.py::TestClubs.test_standard_user_cannot_create_club (L19) |
| `POST /finance/entry` | yes | true no-mock HTTP | backend/tests/api/test_extended_finance_endpoints.py<br>backend/tests/e2e/test_security_matrix.py<br>backend/tests/e2e/test_v2_verification.py<br>backend/tests/e2e/test_v3_verification.py | backend/tests/api/test_extended_finance_endpoints.py::ledger_entry_id (L9)<br>backend/tests/e2e/test_security_matrix.py::TestFinanceAudit.test_receipt_method_saved (L336)<br>+8 additional hit(s) |
| `POST /finance/entry/<entry_id>/reverse` | yes | true no-mock HTTP | backend/tests/api/test_extended_finance_endpoints.py | backend/tests/api/test_extended_finance_endpoints.py::TestLedgerReversal.test_reverse_nonexistent_entry_returns_error (L83)<br>backend/tests/api/test_extended_finance_endpoints.py::TestLedgerReversal.test_reverse_entry_succeeds (L93)<br>+1 additional hit(s) |
| `POST /finance/invoices/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_finance_endpoints.py | backend/tests/api/test_extended_finance_endpoints.py::TestInvoiceCreate.test_create_invoice_missing_fields_returns_422 (L36)<br>backend/tests/api/test_extended_finance_endpoints.py::TestInvoiceCreate.test_create_invoice_with_valid_data_succeeds (L44)<br>+2 additional hit(s) |
| `POST /import/commit/<job_id>` | yes | true no-mock HTTP | backend/tests/e2e/test_security_matrix.py | backend/tests/e2e/test_security_matrix.py::TestImportPersistence.test_import_creates_club_records (L243) |
| `POST /import/preview` | yes | true no-mock HTTP | backend/tests/api/test_import_endpoints.py<br>backend/tests/e2e/test_security_matrix.py | backend/tests/api/test_import_endpoints.py::TestCSVImport.test_preview_csv (L17)<br>backend/tests/e2e/test_security_matrix.py::TestImportPersistence.test_import_creates_club_records (L230) |
| `POST /inspections/cycles/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionCyclesExtended.test_create_cycle_missing_required_returns_422 (L122) |
| `POST /inspections/records/<record_id>/finalize` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionRecordsExtended.test_finalize_nonexistent_record_returns_error (L152) |
| `POST /inspections/records/<record_id>/items/<item_id>/score` | yes | true no-mock HTTP | backend/tests/api/test_full_120_coverage.py | backend/tests/api/test_full_120_coverage.py::TestInspectionScoreItem.test_score_item_nonexistent_record_returns_422 (L21)<br>backend/tests/api/test_full_120_coverage.py::TestInspectionScoreItem.test_score_item_requires_auth (L29)<br>+2 additional hit(s) |
| `POST /inspections/records/<record_id>/reinspect` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionRecordsExtended.test_reinspect_nonexistent_record_returns_error (L159) |
| `POST /inspections/records/start` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestInspectionRecordsExtended.test_start_record_missing_data_returns_422 (L136) |
| `POST /inspections/templates/<template_id>/versions` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::template_with_version (L33)<br>backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateVersions.test_create_version_redirects (L75) |
| `POST /inspections/templates/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py<br>backend/tests/api/test_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::inspection_template (L9)<br>backend/tests/api/test_inspection_endpoints.py::TestInspectionTemplates.test_create_template (L15) |
| `POST /inspections/versions/<version_id>/items` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateVersions.test_add_item_to_version (L93) |
| `POST /inspections/versions/<version_id>/publish` | yes | true no-mock HTTP | backend/tests/api/test_extended_inspection_endpoints.py | backend/tests/api/test_extended_inspection_endpoints.py::TestTemplateVersions.test_publish_version (L109) |
| `POST /members/<id>/memberships` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberMemberships.test_add_membership_requires_club_id (L118)<br>backend/tests/api/test_member_endpoints.py::TestMemberMemberships.test_add_membership_with_nonexistent_club (L126) |
| `POST /members/<id>/memberships/<membership_id>/confirm` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberMemberships.test_confirm_nonexistent_membership_redirects (L134) |
| `POST /members/<id>/memberships/<membership_id>/leave` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberMemberships.test_leave_nonexistent_membership_redirects (L140) |
| `POST /members/<id>/tags` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberTags.test_add_tag_requires_tag_name (L148)<br>backend/tests/api/test_member_endpoints.py::TestMemberTags.test_add_tag_success_redirects (L156)<br>+2 additional hit(s) |
| `POST /members/<id>/update` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberUpdate.test_update_redirects_on_success (L97)<br>backend/tests/api/test_member_endpoints.py::TestMemberUpdate.test_update_nonexistent_member_redirects (L109) |
| `POST /members/create` | yes | true no-mock HTTP | backend/tests/api/test_member_endpoints.py | backend/tests/api/test_member_endpoints.py::TestMemberCreate.test_create_requires_user_id (L57)<br>backend/tests/api/test_member_endpoints.py::TestMemberCreate.test_create_with_missing_user_id_returns_error (L61)<br>+1 additional hit(s) |
| `POST /platform/tenants/<tenant_id>/toggle` | yes | true no-mock HTTP | backend/tests/api/test_platform_endpoints.py | backend/tests/api/test_platform_endpoints.py::TestPlatformTenantDetail.test_toggle_tenant_status (L54) |
| `POST /platform/tenants/create` | yes | true no-mock HTTP | backend/tests/api/test_platform_endpoints.py | backend/tests/api/test_platform_endpoints.py::TestPlatformTenantCreate.test_create_tenant_missing_fields_returns_422 (L25)<br>backend/tests/api/test_platform_endpoints.py::TestPlatformTenantCreate.test_create_tenant_with_valid_data (L33) |
| `POST /remediation/<task_id>/note` | yes | true no-mock HTTP | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py | backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py::TestRemediationDetail.test_remediation_note_nonexistent_task (L95) |
| `POST /remediation/<task_id>/status` | yes | true no-mock HTTP | backend/tests/api/test_security_negatives.py<br>backend/tests/e2e/test_security_matrix.py | backend/tests/api/test_security_negatives.py::TestABACResourceLoaderWiring.test_remediation_status_update_uses_loader (L197)<br>backend/tests/e2e/test_security_matrix.py::TestCrossTenantMutation.test_cannot_update_tenant_b_remediation (L305) |
| `POST /risk/cases/<case_id>/evidence` | yes | true no-mock HTTP | backend/tests/e2e/test_security_matrix.py | backend/tests/e2e/test_security_matrix.py::TestHTMXEvidenceFragment.test_evidence_upload_returns_fragment (L409) |
| `POST /risk/cases/<case_id>/transition` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py | backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseTransition.test_transition_new_case_to_under_review (L118)<br>backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseTransition.test_invalid_transition_returns_error (L128)<br>+2 additional hit(s) |
| `POST /risk/cases/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py | backend/tests/api/test_extended_risk_endpoints.py::risk_case (L33)<br>backend/tests/api/test_extended_risk_endpoints.py::TestRiskCaseCreate.test_create_case_from_event (L69)<br>+2 additional hit(s) |
| `POST /risk/events/create` | yes | true no-mock HTTP | backend/tests/api/test_extended_risk_endpoints.py<br>backend/tests/api/test_security_negatives.py<br>backend/tests/e2e/test_roadmap_verification.py | backend/tests/api/test_extended_risk_endpoints.py::risk_event (L10)<br>backend/tests/api/test_security_negatives.py::TestCrossTenantFKInjection.test_inject_tenant_b_room_id (L114)<br>+4 additional hit(s) |
| `POST /rollcall/floor/<floor_id>/submit` | yes | true no-mock HTTP | backend/tests/e2e/test_v2_verification.py<br>backend/tests/e2e/test_v3_verification.py | backend/tests/e2e/test_v2_verification.py::TestVAL01_ReasonEnforcement.test_invalid_reason_code_cleared (L171)<br>backend/tests/e2e/test_v3_verification.py::TestVAL02_ReasonQuality.test_invalid_reason_logged (L237) |

## API Test Classification
1. True No-Mock HTTP
- `backend/tests/api/test_admin_endpoints.py`
- `backend/tests/api/test_auth_endpoints.py`
- `backend/tests/api/test_club_endpoints.py`
- `backend/tests/api/test_extended_admin_endpoints.py`
- `backend/tests/api/test_extended_auth_endpoints.py`
- `backend/tests/api/test_extended_club_rollcall_remediation_import_endpoints.py`
- `backend/tests/api/test_extended_finance_endpoints.py`
- `backend/tests/api/test_extended_inspection_endpoints.py`
- `backend/tests/api/test_extended_risk_endpoints.py`
- `backend/tests/api/test_finance_endpoints.py`
- `backend/tests/api/test_full_120_coverage.py`
- `backend/tests/api/test_import_endpoints.py`
- `backend/tests/api/test_inspection_endpoints.py`
- `backend/tests/api/test_member_endpoints.py`
- `backend/tests/api/test_platform_endpoints.py`
- `backend/tests/api/test_rbac_enforcement.py` (mixed HTTP + non-HTTP)
- `backend/tests/api/test_remediation_endpoints.py`
- `backend/tests/api/test_report_endpoints.py`
- `backend/tests/api/test_risk_endpoints.py`
- `backend/tests/api/test_security_negatives.py`
- `backend/tests/api/test_tenant_isolation.py`
- `backend/tests/e2e/test_login_flow.py`
- `backend/tests/e2e/test_roadmap_verification.py` (mixed HTTP + direct service checks)
- `backend/tests/e2e/test_security_matrix.py`
- `backend/tests/e2e/test_v2_verification.py`
- `backend/tests/e2e/test_v3_verification.py`

2. HTTP with Mocking
- None detected.

3. Non-HTTP (unit/integration without HTTP)
- `backend/tests/unit/test_auth_service.py`
- `backend/tests/unit/test_encryption_service.py`
- `backend/tests/unit/test_finance_service.py`
- `backend/tests/unit/test_permission_service.py`
- `backend/tests/unit/test_risk_service.py`
- `backend/tests/unit/test_validators.py`
- `backend/tests/api/test_rbac_enforcement.py::TestTenantIsolation.*` (direct `tenant_query`)
- `backend/tests/e2e/test_roadmap_verification.py::TestFLOW01_AutoRemediation.*` (direct `finalize_inspection` service call)

## Mock Detection
- Static grep found no executable mocks/stubs in test code (`rg -ni "mock|patch|monkeypatch|stub|magicmock|unittest\.mock|pytest_mock|vi\.mock|jest\.mock|sinon\.stub|dependency_overrides" backend/tests`).
- One comment-only occurrence of ?Mock? exists at `backend/tests/e2e/test_security_matrix.py:359`; no mocking API usage was found.

## Coverage Summary
- Total endpoints: **118**
- Endpoints with HTTP tests: **118**
- Endpoints with TRUE no-mock tests: **118**
- HTTP coverage: **100.0%**
- True API coverage: **100.0%**

## Unit Test Summary
### Backend Unit Tests
- Test files:
  - backend/tests/unit/test_auth_service.py
  - backend/tests/unit/test_encryption_service.py
  - backend/tests/unit/test_finance_service.py
  - backend/tests/unit/test_permission_service.py
  - backend/tests/unit/test_risk_service.py
  - backend/tests/unit/test_validators.py
- Modules covered:
  - Services: `auth_service`, `encryption_service`, `finance_service`, `permission_service`, `risk_service`
  - Utilities: `validators`
- Important backend modules NOT directly unit-tested:
  - `backend/services/import_service.py`
  - `backend/services/inspection_service.py` (covered mostly via HTTP and one direct e2e path, limited isolated unit scope)
  - `backend/services/remediation_service.py`
  - `backend/services/reporting_service.py`
  - `backend/services/session_service.py`

### Frontend Unit Tests (STRICT REQUIREMENT)
- Frontend test files:
  - backend/tests/unit/test_frontend_templates.py
  - backend/tests/unit/test_htmx_attributes.py
- Frameworks/tools detected:
  - `pytest`
  - `BeautifulSoup`
  - Flask `test_client` rendering
- Components/modules covered:
  - Login template structure and HTMX contract (`/auth/login`)
  - Dashboard and authenticated template rendering (`/dashboard/`, `/admin/users`, `/finance/`, `/risk/events`, etc.)
  - Frontend asset wiring checks for HTMX/Tailwind/`app.js`
- Important frontend components/modules NOT directly unit-tested:
  - Direct unit-level behavioral tests of `backend/static/js/app.js` functions (behavior inferred from rendered HTML hooks, not JS execution)
- Mandatory Verdict: **Frontend unit tests: PRESENT**

### Cross-Layer Observation
- Fullstack balance improved: backend HTTP surface is fully covered and frontend template-level tests are materially expanded.

## API Observability Check
- Strong observability overall: tests consistently declare method/path, request payloads, and expected status.
- Remaining weakness: a subset still uses status-only assertions without deep response-body contract checks for every endpoint.

## Test Quality & Sufficiency
- Success paths: broad and explicit across auth, admin, inspections, finance, reports, import, risk, clubs, members, platform.
- Failure/negative paths: strong coverage for auth failure, RBAC/ABAC boundaries, tenant isolation, invalid IDs/data, and forbidden actions.
- Edge/validation cases: present in extended endpoint suites and security matrices.
- Auth/permission depth: high (standard user denial matrices + tenant isolation tests).
- Integration boundaries: DB-backed behavior assertions are used in several suites.
- `run_tests.sh`:
  - Docker-based execution present (`run_tests.sh:23`, `run_tests.sh:43`) -> OK.
  - Local dependency execution also present (`run_tests.sh:7-9`, `run_tests.sh:19`, `run_tests.sh:39`) -> FLAG under strict test-runner rule.

## End-to-End Expectations
- Fullstack expectation for real FE<->BE paths is substantially satisfied by combined API + e2e + frontend-template suites.

## Tests Check
- Static inspection only; no tests or code executed.
- Endpoint coverage mapping is deterministic by `METHOD + resolved PATH`, with parameter-segment normalization for dynamic IDs.

## Test Coverage Score (0?100)
- **93 / 100**

## Score Rationale
- High score drivers: 118/118 HTTP endpoint coverage, no mocking detected in HTTP tests, strong negative/security coverage, and broader frontend template testing.
- Deductions: some assertions remain shallow (status-only), and test runner still supports local non-Docker mode.

## Key Gaps
- No uncovered HTTP endpoints in static mapping.
- Residual quality gaps:
  - Some endpoint tests lack deep response-structure/content assertions.
  - No direct JS runtime unit tests for `backend/static/js/app.js` behavior.

## Confidence & Assumptions
- Confidence: **High**.
- Assumptions:
  - Blueprint registration in `backend/app.py` is the authoritative route prefix source.
  - Decorator-level routes in `backend/blueprints/*_bp.py` fully represent runtime endpoint set.

---

# README Audit
## High Priority Issues
- None.

## Medium Priority Issues
- None.

## Low Priority Issues
- Architecture section is concise; could optionally include request/data flow examples for faster onboarding.

## Hard Gate Failures
- None.

## README Verdict (PASS / PARTIAL PASS / FAIL)
- **PASS**

## Hard Gate Evidence
- Project type declared at top: PASS (`README.md:3`).
- Backend/fullstack startup includes `docker-compose up`: PASS (`README.md:10`).
- Access URL+port documented: PASS (`README.md:13`, `README.md:42`).
- Verification method documented with concrete steps: PASS (`README.md:38-50`).
- Environment rule compliance in README text (no install commands/manual DB setup documented): PASS.
- Demo credentials with role mapping present (auth exists): PASS (`README.md:15-27`).

## Engineering Quality
- Tech stack clarity: strong.
- Architecture explanation: sufficient.
- Testing instructions: concise and Docker-aligned (`README.md:54`).
- Security/roles: credential matrix with roles is explicit.
- Workflow clarity/presentation: clear and actionable.

---

## Final Verdicts
- Test Coverage Audit Verdict: **PASS **
- README Audit Verdict: **PASS**
