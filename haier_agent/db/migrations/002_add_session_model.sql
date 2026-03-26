-- Add model column to sessions for tracking which model was used
ALTER TABLE sessions ADD COLUMN model TEXT DEFAULT '';
