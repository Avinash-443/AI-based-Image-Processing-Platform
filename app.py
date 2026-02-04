from flask import Flask, render_template, request, redirect, session, url_for, flash
import pyrebase
import requests
import os
import secrets
import cloudinary
import cloudinary.uploader
from PIL import Image
from io import BytesIO
import google.generativeai as genai
from google.generativeai.types import content_types
from math import ceil

# Configure Gemini AI
genai.configure(api_key="AIzaSyCIZHJNt0-qOdhkbWKfDjjHcsRPtk_kA6Y")

# Flask app setup
app = Flask(__name__)
app.secret_key = secrets.token_hex(24)

# Firebase Configuration
firebaseConfig = {
    "apiKey": "AIzaSyBRGEp6HlENQb4uy8jpM_6SiM4KZm7XeDU",
    "authDomain": "aibasedimageprocessingplatform.firebaseapp.com",
    "databaseURL": "https://aibasedimageprocessingplatform-default-rtdb.firebaseio.com/",
    "projectId": "aibasedimageprocessingplatform",
    "storageBucket": "aibasedimageprocessingplatform.appspot.com",
    "messagingSenderId": "126682459151",
    "appId": "1:126682459151:web:375d11e6f7dc85dad2077a",
    "measurementId": "G-XXHPKNC3FS"
}

firebase = pyrebase.initialize_app(firebaseConfig)
auth = firebase.auth()
db = firebase.database()

# Cloudinary config
cloudinary.config(
    cloud_name='di0hj80po',
    api_key='546682773794724',
    api_secret='NyOjpoNYBhWgg7bE7xPhoa5rFS8'
)

# Gemini AI function
def generate_description_with_gemini(image_url):
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")

        # Download image bytes
        response = requests.get(image_url)
        image_bytes = response.content

        # Create image input
        image_part = {
            "mime_type": "image/jpeg",  # Or "image/png" based on file
            "data": image_bytes,
        }

        prompt = "Describe the image in detail."
        response = model.generate_content([prompt, image_part])

        return response.text.strip()
    except Exception as e:
        print("Gemini error:", e)
        return "Failed to generate description. Please try again."

@app.route('/')
def home():
    return redirect(url_for('main') if 'user' in session else 'login')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        try:
            user = auth.create_user_with_email_and_password(email, password)
            user_id = user['localId']

            # 🔥 Save the email to the database
            db.child("users").child(user_id).set({"email": email})

            flash("Signup successful! Please log in.", "success")
            return redirect(url_for('login'))
        except requests.exceptions.HTTPError as e:
            try:
                error_message = e.response.json()['error']['message']
                flash("Signup error: " + error_message, "danger")
            except Exception:
                flash("Unexpected signup error occurred.", "danger")
        return render_template('authentication.html')
    return render_template('authentication.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        try:
            user = auth.sign_in_with_email_and_password(email, password)
            session['user'] = user
            return redirect(url_for('main'))
        except requests.exceptions.HTTPError as e:
            try:
                error_message = e.response.json()['error']['message']
                flash("Login error: " + error_message, "danger")
            except:
                flash("Unexpected login error occurred.", "danger")
        return render_template('authentication.html')
    return render_template('authentication.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    flash("Logged out successfully.", "success")
    return redirect(url_for('login'))

@app.route('/main')
def main():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    try:
        image_data = db.child("users").child(user_id).child("images").get(session['user']['idToken']).val()
        image_list = list(image_data.values()) if image_data else []
    except Exception as e:
        image_list = []
        flash("Could not load images: " + str(e), "danger")

    return render_template('main.html', images=image_list)

@app.route('/store', methods=['GET', 'POST'])
def store_new_image_record():
    if 'user' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form.get('imageTitle')
        description = request.form.get('imageDescription')
        file = request.files.get('imageUpload')
        user_id = session['user']['localId']

        if not title or not file:
            flash("Title and image file are required.", "danger")
            return redirect(url_for('store_new_image_record'))

        try:
            upload_result = cloudinary.uploader.upload(file.stream)
            image_url = upload_result['secure_url']
        except Exception as e:
            flash("Image upload failed: " + str(e), "danger")
            return redirect(url_for('store_new_image_record'))

        if not description.strip():
            description = generate_description_with_gemini(image_url)

        try:
            data = {
                "title": title,
                "description": description,
                "image_url": image_url
            }
            db.child("users").child(user_id).child("images").push(data, session['user']['idToken'])
            flash("Image record saved successfully.", "success")
            return redirect(url_for('main'))
        except Exception as e:
            flash("Failed to save image metadata: " + str(e), "danger")

    return render_template('store_new_image_record.html')


@app.route('/view')
def view_uploaded_images():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    page = int(request.args.get('page', 1))
    per_page = 9

    try:
        data = db.child("users").child(user_id).child("images").get(session['user']['idToken']).val()
        images = []
        if data:
            for key, val in data.items():
                val['id'] = key
                images.append(val)

        total_pages = ceil(len(images) / per_page)
        paginated = images[(page-1)*per_page : page*per_page]

        return render_template("view_uploaded_image.html", images=paginated, total_pages=total_pages)
    except Exception as e:
        flash("Failed to load images: " + str(e), "danger")
        return redirect(url_for('main'))

@app.route('/image/<image_id>')
def view_image_detail(image_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    try:
        image = db.child("users").child(user_id).child("images").child(image_id).get(session['user']['idToken']).val()
        if image:
            return render_template("view_image_details.html", image=image, image_id=image_id)
        flash("Image not found.", "danger")
    except Exception as e:
        flash("Error loading image: " + str(e), "danger")
    return redirect(url_for('view_uploaded_images'))

@app.route('/image/<image_id>/delete', methods=['POST'])
def delete_image(image_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    try:
        image = db.child("users").child(user_id).child("images").child(image_id).get(session['user']['idToken']).val()
        if image:
            # Delete from Cloudinary
            public_id = image['image_url'].split('/')[-1].split('.')[0]
            cloudinary.uploader.destroy(public_id)

            # Delete from Firebase
            db.child("users").child(user_id).child("images").child(image_id).remove(session['user']['idToken'])
            flash("Image deleted successfully.", "success")
    except Exception as e:
        flash("Failed to delete image: " + str(e), "danger")
    return redirect(url_for('view_uploaded_images'))

@app.route('/image/<image_id>/update', methods=['GET', 'POST'])
def update_image_form(image_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    if request.method == 'POST':
        new_title = request.form.get('title')
        new_description = request.form.get('description')
        new_image = request.files.get('image')

        try:
            image = db.child("users").child(user_id).child("images").child(image_id).get(session['user']['idToken']).val()
            if not image:
                flash("Image not found.", "danger")
                return redirect(url_for('view_uploaded_images'))

            updated_data = {
                "title": new_title,
                "description": new_description
            }

            if new_image:
                # Remove old image
                old_public_id = image['image_url'].split('/')[-1].split('.')[0]
                cloudinary.uploader.destroy(old_public_id)

                # Upload new image
                upload_result = cloudinary.uploader.upload(new_image.stream)
                updated_data["image_url"] = upload_result['secure_url']

            db.child("users").child(user_id).child("images").child(image_id).update(updated_data, session['user']['idToken'])
            flash("Image updated successfully.", "success")
            return redirect(url_for('view_image_detail', image_id=image_id))
        except Exception as e:
            flash("Update failed: " + str(e), "danger")
            return redirect(url_for('update_image_form', image_id=image_id))

    try:
        image = db.child("users").child(user_id).child("images").child(image_id).get(session['user']['idToken']).val()
        return render_template("update_image.html", image=image, image_id=image_id)
    except Exception as e:
        flash("Failed to load image for update: " + str(e), "danger")
        return redirect(url_for('view_uploaded_images'))


@app.route('/share_gallery')
def share_gallery():
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    all_images = db.child("users").child(user_id).child("images").get(session['user']['idToken']).val()
    images = [{"id": key, **val} for key, val in (all_images or {}).items()]
    return render_template("share_gallery.html", images=images)

@app.route('/share_and_download/<image_id>')
def share_and_download(image_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    user_id = session['user']['localId']
    image = db.child("users").child(user_id).child("images").child(image_id).get(session['user']['idToken']).val()
    
    if image:
        image['id'] = image_id  # ✅ Add this line
        return render_template("share_and_download.html", image=image)
    
    flash("Image not found", "danger")
    return redirect(url_for('view_uploaded_images'))


@app.route('/share_with_friends/<image_id>', methods=['GET', 'POST'])
def share_with_friends(image_id):
    results = []
    if request.method == 'POST' and 'search_email' in request.form:
        query = request.form['search_email']
        all_users = db.child("users").get().val()
        
        if all_users:
            results = [
                info['email']
                for uid, info in all_users.items()
                if info and isinstance(info, dict) and 'email' in info and query.lower() in info['email'].lower()
            ]
    
    return render_template("share_with_friends.html", image_id=image_id, results=results)


@app.route('/send_image_to_friend/<image_id>', methods=['POST'])
def send_image_to_friend(image_id):
    if 'user' not in session:
        return redirect(url_for('login'))

    sender_id = session['user']['localId']
    id_token = session['user']['idToken']
    recipient_email = request.form['recipient_email']

    try:
        # ✅ Get all users and find recipient ID
        all_users = db.child("users").get(id_token).val()
        recipient_id = None
        for uid, user_data in all_users.items():
            if isinstance(user_data, dict) and user_data.get("email") == recipient_email:
                recipient_id = uid
                break

        if not recipient_id:
            flash("Recipient not found.", "danger")
            return redirect(url_for('view_uploaded_images'))

        # ✅ Get the image to be shared
        image = db.child("users").child(sender_id).child("images").child(image_id).get(id_token).val()
        if not image:
            flash("Image not found.", "danger")
            return redirect(url_for('view_uploaded_images'))

        # ✅ Push to recipient's images
        db.child("users").child(recipient_id).child("images").push({
            "title": image.get("title"),
            "description": image.get("description"),
            "image_url": image.get("image_url"),
            "shared_by": session['user'].get("email")  # optional tag
        }, id_token)

        flash("Image shared successfully!", "success")
        return redirect(url_for('view_uploaded_images'))

    except Exception as e:
        flash("Failed to share image: " + str(e), "danger")
        return redirect(url_for('view_uploaded_images'))


if __name__ == "__main__":
    app.run(debug=True)
