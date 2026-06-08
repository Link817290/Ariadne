# System Architecture

## High-Level Design
The system follows a modular pipeline architecture with three main stages.

## Data Flow
1. Files arrive in `inbox/`
2. Classifier determines file type and routing
3. Processor transforms data according to rules
4. Output is written to destination directories

## Error Handling
All stages implement retry logic with exponential backoff.
Failed files are moved to `errors/` with metadata.
