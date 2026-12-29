-- =============================================================================
-- HIMSHIELD AI — Migration 002: Row Level Security (Supabase / PostGIS)
-- Note: FastAPI service-role accesses backend tables through controlled APIs.
-- Public anon clients NEVER receive write access to official/admin tables.
-- =============================================================================

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE districts ENABLE ROW LEVEL SECURITY;
ALTER TABLE road_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE weather_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE rainfall_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE official_warnings ENABLE ROW LEVEL SECURITY;
ALTER TABLE landslide_inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE terrain_layers ENABLE ROW LEVEL SECURITY;
ALTER TABLE risk_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE incident_media ENABLE ROW LEVEL SECURITY;
ALTER TABLE road_status ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_sync_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE alert_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_settings ENABLE ROW LEVEL SECURITY;

-- Helper function to look up role of current authenticated Supabase user
CREATE OR REPLACE FUNCTION public.current_app_role()
RETURNS TEXT AS $$
    SELECT role FROM public.users WHERE id = auth.uid();
$$ LANGUAGE sql STABLE SECURITY DEFINER;

-- Public read-only access for reference & hazard awareness datasets
CREATE POLICY "public_read_districts" ON districts FOR SELECT USING (TRUE);
CREATE POLICY "public_read_roads" ON road_segments FOR SELECT USING (TRUE);
CREATE POLICY "public_read_weather" ON weather_observations FOR SELECT USING (TRUE);
CREATE POLICY "public_read_rainfall" ON rainfall_records FOR SELECT USING (TRUE);
CREATE POLICY "public_read_warnings" ON official_warnings FOR SELECT USING (TRUE);
CREATE POLICY "public_read_inventory" ON landslide_inventory FOR SELECT USING (TRUE);
CREATE POLICY "public_read_terrain" ON terrain_layers FOR SELECT USING (TRUE);
CREATE POLICY "public_read_risk" ON risk_assessments FOR SELECT USING (TRUE);
CREATE POLICY "public_read_road_status" ON road_status FOR SELECT USING (TRUE);
CREATE POLICY "public_read_notifications" ON notifications FOR SELECT USING (TRUE);
CREATE POLICY "public_read_data_sources" ON data_sources FOR SELECT USING (TRUE);

-- Users table: users can read/update only their own non-role fields; admins manage all
CREATE POLICY "users_self_read" ON users
    FOR SELECT USING (id = auth.uid() OR public.current_app_role() = 'admin');
CREATE POLICY "users_admin_manage" ON users
    FOR ALL USING (public.current_app_role() = 'admin');

-- Incidents: public sees verified/resolved/demo; authenticated users see their own pending;
-- moderators & admins see and moderate all.
CREATE POLICY "incidents_select_policy" ON incidents
    FOR SELECT USING (
        verification_status IN ('verified', 'resolved')
        OR is_demo = TRUE
        OR reporter_id = auth.uid()
        OR public.current_app_role() IN ('moderator', 'admin')
    );

CREATE POLICY "incidents_insert_auth" ON incidents
    FOR INSERT WITH CHECK (
        auth.uid() IS NOT NULL
        AND reporter_id = auth.uid()
        AND verification_status = 'pending'
    );

CREATE POLICY "incidents_moderate_update" ON incidents
    FOR UPDATE USING (public.current_app_role() IN ('moderator', 'admin'));

CREATE POLICY "incidents_admin_delete" ON incidents
    FOR DELETE USING (public.current_app_role() = 'admin');

-- Incident media follows parent incident visibility
CREATE POLICY "media_select_policy" ON incident_media
    FOR SELECT USING (
        EXISTS (SELECT 1 FROM incidents i WHERE i.id = incident_id)
    );
CREATE POLICY "media_insert_auth" ON incident_media
    FOR INSERT WITH CHECK (auth.uid() IS NOT NULL AND uploaded_by = auth.uid());

-- Internal operational tables restricted to admin / analyst
CREATE POLICY "sync_logs_admin_read" ON api_sync_logs
    FOR SELECT USING (public.current_app_role() IN ('admin', 'analyst'));
CREATE POLICY "audit_logs_admin_read" ON audit_logs
    FOR SELECT USING (public.current_app_role() = 'admin');
CREATE POLICY "alert_rules_admin_all" ON alert_rules
    FOR ALL USING (public.current_app_role() = 'admin');
CREATE POLICY "app_settings_admin_all" ON app_settings
    FOR ALL USING (public.current_app_role() = 'admin');
