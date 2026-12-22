"""Fictional, reproducible PDFs. Only the contents below reach the index."""

from io import BytesIO

from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

TRAVEL = "Travel Handbook.pdf"
DEVICES = "Device Catalog.pdf"
STUDIO = "Studio Guide.pdf"

travel = [
    (
        "Expense claims",
        "The reimbursement team reviews travel expenses after each trip. Travel receipts must be submitted within 14 calendar days of returning home. Include itemized invoices and the actual dates of service. A card statement alone cannot establish the business purpose of a purchase.",
        "File expense claims in the Atlas portal under Trips. Use one report for the entire itinerary, even if multiple project codes apply. The portal accepts photos of paper receipts and digital copies of email invoices. Bank transfers are processed after the final approval.",
    ),
    (
        "Local transport",
        "Use the train or a city bus when available. The daily taxi allowance is INR 800 per traveller. A shared ride counts once and the person paying must list the names of all passengers. Client transfers arranged by a hotel are accounted for separately.",
        "Late-night airport pickups require approval from the duty manager. Save the confirmation with your receipt. If a flight is delayed, send the new arrival time to the travel desk before leaving the airport. The desk can reschedule a reserved pickup.",
    ),
    (
        "Hotel bookings",
        "The standard hotel limit is INR 4500 per night before taxes. Choose a property from the approved list near the meeting site. Contact the operations team before exceeding the limit when an event affects local room availability. Do not split the bill to stay below the cap.",
        "Cancel hotel reservations at least 24 hours before check-in to avoid a fee. Use the original booking channel and keep the cancellation email. A hotel deposit is reconciled against the final invoice. A personal extension at the property requires a separate reservation.",
    ),
    (
        "Meal allowances",
        "The domestic meal allowance is INR 1200 per day. Breakfast provided by the hotel is excluded from the claim. Enter each meal as a separate line and attach a receipt for the full bill. Alcohol and minibar purchases are personal expenses.",
        "The client lunch limit is INR 2000 per person. Record the name of the customer and the purpose of the meeting. A lunch hosted by the client does not qualify for reimbursement. Meals charged to a conference pass cannot be claimed again.",
    ),
    (
        "Rail reservations",
        "For intercity travel, the standard rail class is AC Chair Car. Book through the travel desk to access preferred fares. An overnight service may offer alternative seating. Contact the coordinator for an accessible compartment when requesting travel assistance.",
        "Rail tickets should be booked at least 7 days before departure. Include the station code on both legs of the journey. Return tickets are only valid for the dates shown on the itinerary. Keep the ticket until the claim has been settled.",
    ),
    (
        "Flight changes",
        "Flights shorter than four hours must be booked in economy class. Compare nearby airports and the total transfer time when choosing an itinerary. A flexible fare is permitted if the event date is still provisional. Retain the original booking and any amendments.",
        "The flight change fee cap is INR 2500 per ticket. Notify the travel desk before making changes through the airline. When a carrier cancels a flight, request a replacement from the carrier first. Review your onward connections after any change.",
    ),
    (
        "Travel advances",
        "A cash advance covers up to 60 percent of approved travel expenses. Enter an estimate with the destination, duration and expected local charges. Any advance must be approved before ticketing. Do not request an advance for accommodation already paid by the company.",
        "Return unused advance funds within 5 working days of arriving home. Use the settlement reference on the transfer. A new advance cannot be issued until the previous balance is cleared. Contact the accounts team to reconcile a missing transfer.",
    ),
    (
        "Overseas travel",
        "International travel requires sign-off from the regional director. Submit the itinerary with the invitation from the host organization. Check transit rules for each stop and allow enough time for changes. Keep the host contact and travel desk details available offline.",
        "Submit visa requests at least 30 days before departure. Upload the appointment confirmation to the travel portal. Check the spelling on the ticket against the passport before the booking is approved. Passport renewal is a personal responsibility.",
    ),
    (
        "Conference access",
        "The conference registration budget is INR 18000 per attendee. Submit the agenda and a summary of how the event supports the project. If there is a group discount, coordinate the registration through the learning team. Travel and accommodation use separate budgets.",
        "Conference notes are due within 10 business days of the event. Include useful contacts and relevant sessions. The team coordinator can arrange a short presentation. If an event is cancelled, use the original registration reference to request a refund.",
    ),
    (
        "Baggage and equipment",
        "The checked baggage allowance is 20 kilograms on domestic flights. Carry sensitive equipment in the cabin where the carrier allows it. Label the outside of each case with the office contact. Keep the airline baggage tag until delivery.",
        "Report lost baggage to the airline service counter before leaving arrivals. Request a written reference and notify the travel desk. Damaged business equipment must be assessed by the device team after return. Keep any repair invoices for the expense report.",
    ),
]

devices = [
    (
        "AX-401",
        "Harbor",
        "portable scanner",
        "18 months",
        "USB-C",
        "The auto feeder accepts ten sheets. Wipe the guide rollers with a dry cloth after each field visit.",
    ),
    (
        "AX-410",
        "Cliff",
        "portable scanner",
        "24 months",
        "Micro USB",
        "This scanner has a manual paper guide. Unlock the reader before connecting the power supply.",
    ),
    (
        "AX-411",
        "Cove",
        "portable scanner",
        "12 months",
        "USB-B",
        "The wide glass tray accepts folded receipts. Close the lid before transporting this scanner.",
    ),
    (
        "LX-202",
        "Cedar",
        "label printer",
        "36 months",
        "Ethernet",
        "Use a direct connection for bulk printing. Feed the label roll from below and align the markers.",
    ),
    (
        "LX-220",
        "Pine",
        "label printer",
        "15 months",
        "Bluetooth",
        "Pair only one handheld device at a time. Remove the label roll before storing this printer.",
    ),
    (
        "LX-222",
        "Maple",
        "label printer",
        "9 months",
        "USB-A",
        "Run calibration after loading new labels. The status light turns green when the printer is ready.",
    ),
    (
        "MX-105",
        "Dune",
        "tracking beacon",
        "30 months",
        "NFC",
        "Keep the beacon away from metal surfaces. Check the location marker after each battery change.",
    ),
    (
        "MX-150",
        "Reef",
        "tracking beacon",
        "21 months",
        "Wi-Fi",
        "Install the beacon on a wall facing the main aisle. Leave the front panel clear of labels.",
    ),
    (
        "MX-151",
        "Bay",
        "tracking beacon",
        "27 months",
        "Zigbee",
        "Register the beacon in the inventory console. Wait for a steady blue light before mounting it.",
    ),
    (
        "MX-115",
        "Delta",
        "tracking beacon",
        "6 months",
        "LoRa",
        "Record the installation date on the back panel. Inspect the weather seal before outdoor use.",
    ),
]


def device_pages():
    for sku, name, kind, months, port, note in devices:
        yield (
            f"{name} {kind}",
            f"The {sku} model is part of the {name} series. The warranty for {sku} lasts {months} from delivery. Coverage includes faults in the housing and onboard electronics. The service desk checks the serial number against the original purchase order before authorizing repairs.",
            f"The {name} {kind} uses {port} for connectivity. {note} Send the device to the service desk in its protective case. Include a description of the issue and a contact number for the return shipment.",
        )


studio = [
    (
        "Studio hours",
        "The design studio is open from Monday to Saturday. The studio closes at 6 pm on Saturdays. Visitors must sign in at reception before joining their host. Group visits should be arranged ahead of time so the host can reserve a table.",
        "Mira Sen manages the studio calendar. Send booking changes to the coordinator and include the event reference in the subject line. Bookings without a named host are released at the start of each day. Return keys to reception before departure.",
    ),
    (
        "Meeting spaces",
        "Choose a room based on attendance and equipment needs. The Indigo room seats 16 people and has a projector. Keep the chairs inside the room after meetings. Use the display panel near the entrance to release an unused reservation.",
        "The Saffron room is on the third floor near the lift. A large whiteboard is mounted on the back wall. Ask at reception for additional markers. For large presentations, use the auditorium and arrange an audio check in advance.",
    ),
    (
        "Equipment loans",
        "Studio cameras can be borrowed for 3 days at a time. A checkout form is required for every loan. Record the accessories taken with the kit. A team lead must approve any extension before the booking ends. Inspect the lens and report damage on return.",
        "Leave returned tripods at the equipment counter in Room B. Attach the loan receipt to the carry bag. The technician records the condition of each item and closes the loan. Accessories left at reception will be forwarded to the counter.",
    ),
    (
        "Printing services",
        "The print desk handles large posters and bound project notes. Colour printing costs INR 8 per sheet. Add the project code to the print request. Send a proof copy to the reviewer before confirming a large batch. Recycled paper is available on request.",
        "Poster orders need 2 working days for production. Submit the final design with embedded fonts and the required paper size. Rolled posters are collected from the dispatch window. Check the label on the tube before leaving the studio.",
    ),
    (
        "New members",
        "All members attend a studio orientation before booking equipment. Orientation sessions begin at 10 am every Wednesday. New members receive a short tour and a demonstration of the booking system. Bring your badge to the induction desk.",
        "Nikhil Rao issues replacement studio badges. Report a missing badge to reception so the old record can be closed. A temporary visitor pass can be arranged while a replacement is being prepared. Return the temporary pass at the end of the day.",
    ),
]
BOOKS = {TRAVEL: travel, DEVICES: list(device_pages()), STUDIO: studio}


def make_pdf(name):
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(540, 610), invariant=True, pageCompression=1)
    canvas.setTitle(name[:-4])
    canvas.setAuthor("Folio Samples")
    for page, (title, overview, detail) in enumerate(BOOKS[name], 1):
        canvas.setFillColorRGB(0.96, 0.95, 1)
        canvas.rect(0, 500, 540, 110, stroke=0, fill=1)
        canvas.setFillColorRGB(0.34, 0.24, 0.66)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(40, 568, "FOLIO    /    " + name[:-4].upper())
        canvas.setFillColorRGB(0.12, 0.11, 0.23)
        canvas.setFont("Times-Bold", 26)
        canvas.drawString(40, 522, title + ".")
        y = 458
        canvas.setFont("Helvetica", 13)
        for paragraph in [overview, detail]:
            for line in simpleSplit(paragraph, "Helvetica", 13, 460):
                canvas.drawString(40, y, line)
                y -= 21
            y -= 22
        assert y > 65
        canvas.setFont("Helvetica", 10)
        canvas.setFillColorRGB(0.36, 0.32, 0.52)
        canvas.drawString(40, 35, "Fictional sample document.")
        canvas.drawRightString(500, 35, f"{page} / {len(BOOKS[name])}")
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()
