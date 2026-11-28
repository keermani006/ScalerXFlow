-- ============================================================================
-- QueueMitra — My Visit Kit Persistence & Row Level Security (RLS)
-- ============================================================================
-- Run this SQL in your Supabase Dashboard -> SQL Editor after 001.

-- ----------------------------------------------------------------------------
-- 1. Table: public.visit_kits
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.visit_kits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    service_name TEXT NOT NULL,
    service_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    destination_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    preparation_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    uncertainties JSONB NOT NULL DEFAULT '[]'::jsonb,
    sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_visit_kits_user_updated
    ON public.visit_kits (user_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_visit_kits_conversation
    ON public.visit_kits (conversation_id);

DROP TRIGGER IF EXISTS trg_visit_kits_updated_at ON public.visit_kits;
CREATE TRIGGER trg_visit_kits_updated_at
    BEFORE UPDATE ON public.visit_kits
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ----------------------------------------------------------------------------
-- 2. Table: public.visit_kit_checklist
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.visit_kit_checklist (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    visit_kit_id UUID NOT NULL REFERENCES public.visit_kits(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    item_type TEXT NOT NULL CHECK (item_type IN ('document', 'pre_visit')),
    item_name TEXT NOT NULL,
    is_completed BOOLEAN NOT NULL DEFAULT false,
    verification_status TEXT NOT NULL DEFAULT 'needs_confirmation'
        CHECK (verification_status IN ('verified', 'conditional', 'needs_confirmation')),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_visit_kit_checklist_kit_order
    ON public.visit_kit_checklist (visit_kit_id, sort_order ASC);

CREATE INDEX IF NOT EXISTS idx_visit_kit_checklist_user
    ON public.visit_kit_checklist (user_id);

DROP TRIGGER IF EXISTS trg_visit_kit_checklist_updated_at ON public.visit_kit_checklist;
CREATE TRIGGER trg_visit_kit_checklist_updated_at
    BEFORE UPDATE ON public.visit_kit_checklist
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ----------------------------------------------------------------------------
-- 3. Row Level Security (RLS)
-- ----------------------------------------------------------------------------
ALTER TABLE public.visit_kits ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.visit_kit_checklist ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can select own visit kits" ON public.visit_kits;
CREATE POLICY "Users can select own visit kits"
    ON public.visit_kits FOR SELECT TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own visit kits" ON public.visit_kits;
CREATE POLICY "Users can insert own visit kits"
    ON public.visit_kits FOR INSERT TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own visit kits" ON public.visit_kits;
CREATE POLICY "Users can update own visit kits"
    ON public.visit_kits FOR UPDATE TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own visit kits" ON public.visit_kits;
CREATE POLICY "Users can delete own visit kits"
    ON public.visit_kits FOR DELETE TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can select own visit kit checklist" ON public.visit_kit_checklist;
CREATE POLICY "Users can select own visit kit checklist"
    ON public.visit_kit_checklist FOR SELECT TO authenticated
    USING (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.visit_kits vk
            WHERE vk.id = visit_kit_checklist.visit_kit_id
              AND vk.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Users can insert own visit kit checklist" ON public.visit_kit_checklist;
CREATE POLICY "Users can insert own visit kit checklist"
    ON public.visit_kit_checklist FOR INSERT TO authenticated
    WITH CHECK (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.visit_kits vk
            WHERE vk.id = visit_kit_checklist.visit_kit_id
              AND vk.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Users can update own visit kit checklist" ON public.visit_kit_checklist;
CREATE POLICY "Users can update own visit kit checklist"
    ON public.visit_kit_checklist FOR UPDATE TO authenticated
    USING (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.visit_kits vk
            WHERE vk.id = visit_kit_checklist.visit_kit_id
              AND vk.user_id = auth.uid()
        )
    )
    WITH CHECK (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.visit_kits vk
            WHERE vk.id = visit_kit_checklist.visit_kit_id
              AND vk.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Users can delete own visit kit checklist" ON public.visit_kit_checklist;
CREATE POLICY "Users can delete own visit kit checklist"
    ON public.visit_kit_checklist FOR DELETE TO authenticated
    USING (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.visit_kits vk
            WHERE vk.id = visit_kit_checklist.visit_kit_id
              AND vk.user_id = auth.uid()
        )
    );

