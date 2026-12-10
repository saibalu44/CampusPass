import base64
import io

from PIL import Image

from test_roles import PROGRAM


def test_gallery_capacity_and_booking_history(app, client):
    app.test_cli_runner().invoke(args=["create-admin", "host"], input="1234567890\n1234567890\n")
    admin = app.test_client()
    admin.post("/api/login", json=dict(username="host", password="1234567890", role="admin"))
    with io.BytesIO() as stream:
        Image.new("RGB", (25, 15), "orange").save(stream, "PNG")
        image = base64.b64encode(stream.getvalue()).decode()
    root = "/api/admin/programs"
    for invalid in (0, 501, 1.1, True):
        assert admin.post(root, json=PROGRAM | {"total_seats":invalid}).status_code == 400
    for invalid in (["not an image"], [image]*5, ["QQ=="]):
        assert admin.post(root, json=PROGRAM | {"images":invalid}).status_code == 400
    r = admin.post(root, json=PROGRAM | {"images":[image,image], "total_seats":9})
    assert r.status_code == 201
    event = r.json["event_id"]
    edit = f"{root}/{event}"
    path = f"/api/events/{event}"
    assert client.get(path+"/images/1").mimetype == "image/jpeg"
    assert len(client.get(path+"/seats").json["seats"]) == 9
    ticket = dict(attendee_name="Guest", event_id=event, seat_number=9)
    b = client.post("/api/bookings", json=ticket).json
    assert admin.put(edit, json=PROGRAM | {"total_seats":8,"images":[]}).status_code == 409
    assert client.get(path+"/images/1").status_code == 200
    headers = {"Authorization":"Bearer "+b["management_token"]}
    url = "/api/bookings/"+b["reference"]
    assert client.delete(url,headers=headers).status_code == 200
    assert admin.put(edit, json=PROGRAM | {"total_seats":2}).status_code == 200
    assert len(client.get(path+"/seats").json["seats"]) == 2
    assert client.post("/api/bookings",json=ticket).status_code == 400
    assert client.get(url,headers=headers).json["status"] == "cancelled"
    assert admin.put(edit, json=PROGRAM | {"total_seats":10,"images":[]}).status_code == 200
    assert client.get(path+"/images/0").status_code == 404
    assert client.post("/api/bookings", json=ticket).status_code == 201
