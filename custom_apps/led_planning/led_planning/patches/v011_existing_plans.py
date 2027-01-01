"""Plans saved before the service-level safety stock was added keep their days-of-sales rule, so a new calculation of an old draft gives the old numbers.

A new site marks this patch as done without running it, so only sites upgraded from that first version are changed.
"""
import frappe


def execute():
    frappe.db.sql("update `tabLED Plan` set safety_method = 'Days of sales', service_level = 95")
