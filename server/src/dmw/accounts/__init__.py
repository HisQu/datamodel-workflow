"""Accounts and projects (module A).

Owns users, sessions, projects, members, roles and curator assignments. Answers who may do
what: sign up by invitation, log in, and check a permission (`can(user, action, item)`).

Imports only the kernel. Other modules and the API use only what this package exports.
"""
