from setuptools import find_packages, setup

package_name = 'smart_outdoor_assistant'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='linux',
    maintainer_email='linux@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'hardware_node = smart_outdoor_assistant.hardware_node:main',
            'dashboard_node = smart_outdoor_assistant.dashboard_node:main',
            'alert_node = smart_outdoor_assistant.alert_node:main',
            'recommend_node = smart_outdoor_assistant.recommend_node:main',
            'weather_api_node = smart_outdoor_assistant.weather_api_node:main',
        ],
    },
)
