# app.py
# A simple Flask REST API to manage "courses" stored in a JSON file (courses.json).
# Features:
# - CRUD endpoints for courses
# - Auto-generated id starting from 1
# - Validations for required fields, date format, and allowed status values
# - Created_at timestamp on creation
# - Automatic creation of courses.json if it doesn't exist
# - Basic error handling with informative messages and appropriate HTTP status codes
# - Helpful comments for beginners

from flask import Flask, request, jsonify
import os
import json
import datetime

app = Flask(__name__)

# Path to the JSON file that will store courses
DATA_FILE = 'courses.json'

# Allowed status values
ALLOWED_STATUS = {"Not Started", "In Progress", "Completed"}


def ensure_data_file():
    """
    Ensure the data file exists. If it doesn't, create it with an empty list.
    This satisfies requirement: "Make sure the app creates courses.json automatically if it doesn't exist".
    """
    if not os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f)
        except Exception as e:
            # If we cannot create the file, print a message and re-raise
            # (In a real app, you might log this instead.)
            raise RuntimeError(f"Failed to create data file {DATA_FILE}: {e}")


def load_courses():
    """
    Load the list of courses from the JSON file.
    Returns a list (empty list if no courses).
    Raises RuntimeError if there is a read/parse error.
    """
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("Data format invalid: expected a list")
            return data
    except FileNotFoundError:
        # If the file is somehow missing, try to create it and return empty list
        ensure_data_file()
        return []
    except json.JSONDecodeError as e:
        # Corrupted JSON
        raise RuntimeError(f"Error parsing {DATA_FILE}: {e}")
    except Exception as e:
        raise RuntimeError(f"Error reading {DATA_FILE}: {e}")


def save_courses(courses):
    """
    Persist the list of courses back to the JSON file.
    """
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(courses, f, indent=2, ensure_ascii=False)
    except Exception as e:
        raise RuntimeError(f"Error writing to {DATA_FILE}: {e}")


def get_next_id(courses):
    """
    Compute the next ID to assign (auto-generated starting from 1).
    """
    if not courses:
        return 1
    max_id = max((course.get('id', 0) for course in courses), default=0)
    return max_id + 1


def is_valid_date(date_str):
    """
    Validate that date_str is in YYYY-MM-DD format.
    """
    try:
        datetime.datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def validate_course_fields(data, require_id=False):
    """
    Validate incoming course data.
    - Checks for required fields
    - Validates target_date format
    - Validates status value
    Returns a list of error messages (empty if valid).
    """
    errors = []

    if require_id and 'id' not in data:
        errors.append("Missing field: id")

    # Required fields for both create/update
    required = ['name', 'description', 'target_date', 'status']
    for field in required:
        if field not in data or data[field] is None or str(data[field]).strip() == "":
            errors.append(f"Missing field: {field}")

    if 'target_date' in data and not is_valid_date(data['target_date']):
        errors.append("Invalid target_date format. Expected YYYY-MM-DD")

    if 'status' in data and data['status'] not in ALLOWED_STATUS:
        errors.append(f"Invalid status. Allowed values: {', '.join(sorted(ALLOWED_STATUS))}")

    return errors


# Create the data file at startup
ensure_data_file()


@app.route('/api/courses', methods=['POST'])
def create_course():
    """
    POST /api/courses
    Create a new course.
    Required fields in JSON body: name, description, target_date (YYYY-MM-DD), status
    Response: 201 Created with the created course, or 400/500 on error
    """
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'error': 'Request body must be JSON'}), 400

        errors = validate_course_fields(data, require_id=False)
        if errors:
            return jsonify({'errors': errors}), 400

        courses = load_courses()
        new_id = get_next_id(courses)

        course = {
            'id': new_id,
            'name': data['name'],
            'description': data['description'],
            'target_date': data['target_date'],
            'status': data['status'],
            'created_at': datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        }

        courses.append(course)
        save_courses(courses)

        return jsonify(course), 201

    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        # Catch-all for unexpected errors
        return jsonify({'error': 'Internal server error', 'detail': str(e)}), 500


@app.route('/api/courses', methods=['GET'])
def get_all_courses():
    """
    GET /api/courses
    Retrieve all courses.
    """
    try:
        courses = load_courses()
        return jsonify(courses), 200
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'detail': str(e)}), 500


# Support both /api/courses/<id> and /api/courses/<id>/ (trailing slash)
@app.route('/api/courses/<int:course_id>/', methods=['GET'])
@app.route('/api/courses/<int:course_id>', methods=['GET'])
def get_course(course_id):
    """
    GET /api/courses/{id}
    Retrieve a specific course by its id.
    """
    try:
        courses = load_courses()
        course = next((c for c in courses if c.get('id') == course_id), None)
        if course is None:
            return jsonify({'error': 'Course not found'}), 404
        return jsonify(course), 200
    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'detail': str(e)}), 500


@app.route('/api/courses', methods=['PUT'])
def update_course():
    """
    PUT /api/courses
    Update an existing course.
    Requires id in JSON body and all fields to be updated.
    Response: 200 OK with updated course, 400/404/500 on error
    """
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'error': 'Request body must be JSON'}), 400

        if 'id' not in data:
            return jsonify({'error': 'Missing field: id'}), 400

        errors = validate_course_fields(data, require_id=True)
        if errors:
            return jsonify({'errors': errors}), 400

        courses = load_courses()
        index = next((i for i, c in enumerate(courses) if c.get('id') == data['id']), None)
        if index is None:
            return jsonify({'error': 'Course not found'}), 404

        # Update allowed fields
        courses[index]['name'] = data['name']
        courses[index]['description'] = data['description']
        courses[index]['target_date'] = data['target_date']
        courses[index]['status'] = data['status']
        # Do not modify created_at

        save_courses(courses)
        return jsonify(courses[index]), 200

    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'detail': str(e)}), 500


@app.route('/api/courses', methods=['DELETE'])
def delete_course():
    """
    DELETE /api/courses
    Delete a course by id (provided in JSON body: { "id": <int> }).
    Response: 200 OK with confirmation, 400/404/500 on error
    """
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'error': 'Request body must be JSON'}), 400

        if 'id' not in data:
            return jsonify({'error': 'Missing field: id'}), 400

        course_id = data['id']
        courses = load_courses()
        index = next((i for i, c in enumerate(courses) if c.get('id') == course_id), None)
        if index is None:
            return jsonify({'error': 'Course not found'}), 404

        courses.pop(index)
        save_courses(courses)
        return jsonify({'message': f'Course with id {course_id} deleted'}), 200

    except RuntimeError as e:
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'detail': str(e)}), 500


if __name__ == '__main__':
    # Run the Flask development server
    # Note: For production, use a proper WSGI server (e.g., Gunicorn) and configure host/port.
    app.run(debug=True)
