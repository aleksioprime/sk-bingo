"""One round trip per submission, including idempotency and phrase moderation."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    CREATE FUNCTION submit_vote(p_code text,p_token uuid,p_answers int[],p_phrase text)
    RETURNS integer LANGUAGE plpgsql AS $$
    DECLARE
        current_state text;
        tally jsonb;
        seeds jsonb;
        i int;
        path text[];
    BEGIN
        SELECT state, counts, content->'seeds' INTO current_state, tally, seeds
        FROM events WHERE code=p_code FOR UPDATE;
        IF NOT FOUND THEN RETURN 404; END IF;
        IF EXISTS(SELECT FROM submissions WHERE event=p_code AND token=p_token)
        THEN RETURN 200; END IF;
        IF current_state <> 'open' THEN RETURN 409; END IF;
        IF cardinality(p_answers) <> jsonb_array_length(tally) THEN RETURN 422; END IF;
        FOR i IN 1..cardinality(p_answers) LOOP
            IF p_answers[i]<0 OR p_answers[i]>=jsonb_array_length(tally->(i-1))
            THEN RETURN 422; END IF;
            path := ARRAY[(i-1)::text,p_answers[i]::text];
            tally := jsonb_set(tally,path,to_jsonb((tally #>> path)::int+1));
        END LOOP;
        INSERT INTO submissions(event,token) VALUES(p_code,p_token);
        IF p_phrase <> '' THEN
            INSERT INTO phrases(event,phrase,approved) VALUES(p_code,p_phrase,seeds ? p_phrase)
            ON CONFLICT(event,phrase) DO UPDATE SET amount=phrases.amount+1;
        END IF;
        UPDATE events SET counts=tally,n=n+1 WHERE code=p_code;
        RETURN 200;
    END $$""")


def downgrade():
    op.execute("DROP FUNCTION submit_vote(text,uuid,int[],text)")
