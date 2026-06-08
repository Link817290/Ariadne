Meeting Notes: Infrastructure Planning
Date: March 12, 2024
Time: 2:00 PM - 3:30 PM

Attendees:
  * Tom Williams - DevOps Lead
  * Sarah Chen - Engineering Lead  
  * Carlos Mendez - SRE
  * Amy Zhang - Database Admin
  * Frank O'Brien - Security

=== Discussion Topics ===

1) Current State of Infrastructure
   Tom presented the current architecture diagram. We're running 42 services
   across 3 AWS regions. Monthly cloud spend is $48K, up 15% from last quarter.

2) Database Scaling
   Amy flagged that the primary Postgres instance is hitting 75% CPU during
   peak hours. Read replicas are helping but we need a longer-term solution.

3) Security Audit Results
   Frank shared results from the Q1 security audit. 3 critical findings:
   - Outdated TLS certificates on 2 internal services
   - Missing rate limiting on public API
   - Insufficient logging on admin endpoints

4) Disaster Recovery
   Current RPO is 4 hours, RTO is 8 hours. Team agreed these need improvement.

=== Decisions ===

DECISION: Migrate primary database to Aurora PostgreSQL by end of Q2
DECISION: Implement rate limiting on all public endpoints within 2 weeks  
DECISION: Set up cross-region database replication for disaster recovery
DECISION: Target RPO of 1 hour and RTO of 2 hours by June 30
DECISION: Adopt Terraform for all new infrastructure provisioning

=== Action Items ===

* Amy Zhang - Create Aurora migration plan and cost estimate (due: Mar 19)
* Frank O'Brien - Renew all TLS certificates immediately (due: Mar 14)
* Frank O'Brien - Implement API rate limiting (due: Mar 26)
* Carlos Mendez - Set up cross-region replication proof of concept (due: Mar 26)
* Tom Williams - Write Terraform modules for core services (due: Apr 2)
* Sarah Chen - Review and approve infrastructure budget increase (due: Mar 19)
* Carlos Mendez - Add comprehensive logging to admin endpoints (due: Mar 22)

Next meeting: March 26, 2024
