\# BIOATTEND – Fingerprint-Based Student Identification and Attendance System



\*\*A Digital Image Processing Mini Project\*\*



\## Project Overview



BIOATTEND is a web-based fingerprint identification and attendance management system developed using Python, Flask, OpenCV and SQLite.



The system allows administrators to register students, upload fingerprint images, process fingerprint images, identify possible matching fingerprints and maintain student attendance records.



The project demonstrates how digital image processing techniques can be applied to fingerprint-based student identification.



\## Objectives



\- To develop a fingerprint-based student identification prototype.

\- To process fingerprint images using image processing techniques.

\- To compare fingerprint features for candidate identification.

\- To maintain student information and attendance records.

\- To generate attendance summaries and reports.

\- To provide a simple and professional web-based dashboard.



\## Technologies Used



| Technology | Purpose |

|---|---|

| Python | Backend programming |

| Flask | Web application framework |

| OpenCV | Fingerprint image processing |

| NumPy | Numerical operations |

| Pillow | Image handling |

| scikit-image | Image processing support |

| SciPy | Scientific computing |

| SQLite | Database management |

| HTML, CSS, JavaScript | Frontend development |



\## Main Modules



\### 1. Dashboard

Displays student statistics, attendance information and recent activities.



\### 2. Student Registration

Allows administrators to register and manage student details.



\### 3. Fingerprint Enrollment

Allows fingerprint images to be uploaded and associated with student records.



\### 4. Fingerprint Processing

Applies image processing operations such as:

\- Grayscale conversion

\- Gaussian filtering

\- CLAHE enhancement

\- Adaptive thresholding

\- Image thinning

\- Minutiae feature detection



\### 5. Fingerprint Identification

Uses ORB feature extraction, descriptor matching and RANSAC-based geometric verification to identify possible matching candidates.



\### 6. Attendance Management

Maintains attendance records based on the identification workflow.



\### 7. Attendance Reports

Displays attendance summaries and supports report generation.



\## System Architecture



1\. Administrator registers student details.

2\. Fingerprint image is uploaded.

3\. The image processing module enhances the fingerprint.

4\. Fingerprint features are extracted.

5\. The identification module compares features with enrolled fingerprint images.

6\. A possible matching candidate is displayed.

7\. Attendance can be recorded after verification.

8\. Attendance information is stored in the SQLite database.



\## Installation and Setup



\### Prerequisites



\- Python installed

\- Git installed

\- Visual Studio Code or another code editor



\### Step 1: Clone the repository



```bash

git clone https://github.com/nischalams-cell/BIOATTEND-Fingerprint-Attendance-System.git

```



\### Step 2: Open the project folder



```bash

cd BIOATTEND-Fingerprint-Attendance-System

```



\### Step 3: Install dependencies



```bash

pip install flask opencv-contrib-python numpy pillow scikit-image scipy

```



\### Step 4: Run the application



```bash

python app.py

```



\### Step 5: Open the application



Open your browser and visit:



http://127.0.0.1:5000



\## Project Structure



```text

BIOATTEND-Fingerprint-Attendance-System/

│

├── app.py

├── database.py

├── generate\_invalid\_image.py

├── generate\_test\_fingerprint.py

├── .gitignore

│

├── templates/

│   ├── index.html

│   ├── students.html

│   ├── attendance.html

│   ├── attendance\_summary.html

│   ├── course\_wise.html

│   ├── fingerprint\_enrollment.html

│   ├── fingerprint\_identification.html

│   └── fingerprint\_processing.html

│

├── database/

├── fingerprints/

└── processed/

```



\*The database, fingerprints and processed folders are runtime data folders and may be created or populated when the application runs.\*



\## Database



The application uses SQLite to store student and attendance information.



Main database tables:

\- Students

\- Attendance



\## Important Limitations



\- This is an academic prototype that uses uploaded fingerprint images.

\- It does not currently connect to a physical fingerprint scanner.

\- Fingerprint matching scores are experimental and should not be interpreted as calibrated identity probabilities.

\- Identification results should be manually verified before attendance is recorded.

\- The prototype does not implement fingerprint liveness detection.



\## Future Enhancements



\- Integration with a physical fingerprint scanner.

\- Improved fingerprint matching and validation.

\- Fingerprint liveness detection.

\- Mobile application integration.

\- Advanced attendance analytics.

\- Secure authentication and role-based access.



\## Developer Details



\*\*Name:\*\* Nischala M S  

\*\*Register Number:\*\* MCA251202  

\*\*UUCMS Number:\*\* P01BF25S126002  

\*\*Course:\*\* Master of Computer Applications (MCA)  

\*\*College:\*\* St. Philomena's College (Autonomous), Mysuru  

\*\*Academic Year:\*\* 2026–2027



\## Conclusion



BIOATTEND demonstrates the application of digital image processing techniques in fingerprint-based student identification and attendance management. It integrates fingerprint image enhancement, feature matching, student management and attendance reporting into a single web-based prototype.

