CREATE TABLE IF NOT EXISTS public.trip_reviews (
    id BIGSERIAL PRIMARY KEY,
    trip_id BIGINT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT NOT NULL DEFAULT '' CHECK (char_length(review_text) <= 2000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_trip_reviews_trip_user UNIQUE (trip_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_trip_reviews_trip_id
    ON public.trip_reviews (trip_id);

CREATE INDEX IF NOT EXISTS idx_trip_reviews_user_id
    ON public.trip_reviews (user_id);

CREATE OR REPLACE FUNCTION public.set_trip_reviews_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_trip_reviews_updated_at ON public.trip_reviews;
CREATE TRIGGER trg_trip_reviews_updated_at
BEFORE UPDATE ON public.trip_reviews
FOR EACH ROW
EXECUTE FUNCTION public.set_trip_reviews_updated_at();


GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT ALL PRIVILEGES ON TABLE public.trip_reviews TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.trip_reviews TO authenticated;
GRANT SELECT ON TABLE public.trip_reviews TO anon;
GRANT USAGE, SELECT ON SEQUENCE public.trip_reviews_id_seq TO authenticated, service_role;

NOTIFY pgrst, 'reload schema';
